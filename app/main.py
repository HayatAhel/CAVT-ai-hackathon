import hashlib, re, secrets, time
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from .extract import ALLOWED, MAX_BYTES, extract_text, sniff_ok
from pydantic import BaseModel

from .answer import answer
from .audit import Audit
from .auth import COOKIE, TTL, Sessions, authenticate
from .filing import Filing
from .search import blocked_probe, search
from .store import Store, DATA

STATIC = Path(__file__).parent / "static"


def create_app(data=DATA, audit_path=None, filing_log=None, uploads_dir=None):
    app = FastAPI(title="CAVT AI Documentation Officer (prototype, synthetic data)")
    store = Store(data); audit = Audit(audit_path or Path(data) / "audit.jsonl"); uploads = Path(uploads_dir or Path(data) / "uploads"); filing = Filing(data, filing_log, uploads / "proposals.json")

    sessions = Sessions()

    def current_user(request: Request) -> str:
        """The ONLY source of identity: the server-side session. Nothing the browser sends names a user."""
        acct = sessions.account(request.cookies.get(COOKIE))
        if acct not in store.users:
            raise HTTPException(401, "sign in required")
        return acct

    def can_suggest(u): return "internal" in store.users[u]["roles"]       # staff and above; guests cannot
    def is_reviewer(u): return "reviewer" in store.users[u]["roles"]

    def need_filing(u):
        if not can_suggest(u):
            raise HTTPException(403, "your account cannot suggest filings")

    PUBLIC_EX = ["What courses does CAVT offer?", "What are the contact details?", "ما هي شروط القبول؟", "ما هي ساعات الدوام؟"]
    STAFF_EX = ["Find the latest approved information security policy", "What is the latest approved leave and attendance policy?", "ما هي أحدث إجراءات المشتريات المعتمدة؟",
                "What was agreed with Partner X?", "Which correspondence items need follow-up?"]

    def examples(u):
        """Suggested questions, written for what that role does at work. A test asks each one as that role.
        'denied_demo' is the one deliberately unanswerable question, offered only to staff who are not HR."""
        roles = store.users[u]["roles"]
        if "internal" not in roles: return [{"q": q} for q in PUBLIC_EX]
        ex = [{"q": q} for q in STAFF_EX]
        if "procurement" in roles: ex = [{"q": q} for q in ["Find the latest approved procurement procedure", "Which tender evaluation scores are recorded for laboratory equipment?"]] + ex[:3]
        if "hr" in roles: ex = [{"q": "What are the salary adjustments for 2026?"}, {"q": "ملخص قضية انضباطية"}] + ex[:3]
        if "reviewer" in roles: ex = [{"q": "Find the latest approved procurement procedure"}, {"q": "Which correspondence items need follow-up?"}, {"q": "Training report"}]
        if "hr" not in roles: ex.append({"q": "What are the salary adjustments for 2026?", "denied_demo": True, "label": "Demo: restricted HR question (should be denied)"})
        return ex

    def profile(u):
        v = store.users[u]; roles = v["roles"]
        about = ["Search and ask questions about the records your roles allow. Every answer cites its sources."]
        if not can_suggest(u):
            about.append("Your account sees public information only: courses, admission requirements, contact details and opening hours. It cannot suggest filings or read the audit log.")
        else:
            about.append("Suggest where a document should be filed. A reviewer must approve before anything is filed.")
        extra = [r for r in roles if r not in ("public", "internal", "reviewer")]
        if extra:
            about.append("Your role also opens restricted " + ", ".join(extra) + " records. Other people do not see them, not even their titles.")
        if is_reviewer(u):
            about.append("As a reviewer you approve, override or reject waiting filing suggestions, and you can read the audit log.")
        return {"staff_id": v["staff_id"], "name": v["name"], "title": v["title"], "what": v["what"], "roles": roles, "about": about, "examples": examples(u),
                "can": {"suggest_filing": can_suggest(u), "review_filing": is_reviewer(u), "read_audit": is_reviewer(u), "restricted": bool(extra)}}

    class Login(BaseModel):
        staff_id: str
        password: str

    @app.post("/api/login")
    def login(l: Login, response: Response):
        acct = authenticate(store.users, l.staff_id, l.password)
        audit.log(kind="login", staff_id=l.staff_id[:32], ok=bool(acct))
        if not acct:
            raise HTTPException(401, "wrong staff ID or password")
        response.set_cookie(COOKIE, sessions.create(acct), max_age=TTL, httponly=True, samesite="strict")
        return profile(acct)

    @app.post("/api/logout")
    def logout(request: Request, response: Response):
        sessions.end(request.cookies.get(COOKIE)); response.delete_cookie(COOKIE)
        return {"ok": True}

    @app.get("/api/me")
    def me(user: str = Depends(current_user)):
        return profile(user)

    class Ask(BaseModel):
        q: str

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-store"})   # never serve a stale page against a newer API

    @app.post("/api/ask")
    def ask(a: Ask, user: str = Depends(current_user)):
        t0 = time.perf_counter()
        r = answer(store, user, a.q)
        r["ms"] = round((time.perf_counter() - t0) * 1000, 1)
        blocked = blocked_probe(store, user, a.q)
        audit.log(kind="ask", user=user, query=a.q, returned=[c["id"] for c in r["citations"]], found=r["found"], blocked_matches=len(blocked), blocked_ids=blocked)
        return r

    @app.get("/api/search")
    def api_search(q: str, user: str = Depends(current_user)):
        t0 = time.perf_counter()
        r = search(store, user, q)
        out = {"total": r["total"], "ms": round((time.perf_counter() - t0) * 1000, 1),
               "results": [{**h["doc"].public(), "snippet": h["snippet"], "score": h["score"]} for h in r["hits"]]}
        blocked = blocked_probe(store, user, q)
        audit.log(kind="search", user=user, query=q, returned=[x["id"] for x in out["results"]], blocked_matches=len(blocked), blocked_ids=blocked)
        return out

    @app.get("/api/records")
    def records(q: str = "", source: str = "", user: str = Depends(current_user)):
        """Browse the records this account may open. Built only from store.visible(): hidden records leave no title, count or trace."""
        ds = store.visible(user)
        if source: ds = [d for d in ds if d.source == source]
        if q.strip():
            ql = q.strip().lower(); ds = [d for d in ds if ql in (d.title_en + " " + d.title_ar + " " + d.id).lower()]
        audit.log(kind="browse", user=user, query=q, source=source, returned=len(ds))
        return [{**d.public(), "access": d.access, "type": d.doc_type} for d in sorted(ds, key=lambda d: (d.access != "restricted", d.source, d.id))]

    @app.get("/api/filing/categories")
    def categories(user: str = Depends(current_user)):
        need_filing(user)
        return [{"id": c["id"], "name_en": c["name_en"], "name_ar": c["name_ar"], "folder": c["folder"]} for c in filing.guide["categories"]]

    @app.get("/api/doc/{doc_id}")
    def doc(doc_id: str, user: str = Depends(current_user)):
        d = store.get(user, doc_id)
        audit.log(kind="open", user=user, doc=doc_id, allowed=bool(d))
        if not d:
            raise HTTPException(404, "not found")          # identical for 'missing' and 'forbidden'
        txt = d.text or "[scanned document - OCR not run yet; content unavailable]"
        return PlainTextResponse(f"{d.title_en} | {d.title_ar}\nstatus={d.status} version={d.version} source={d.source} path={d.path}\n\n{txt}")

    class Rec(BaseModel):
        text: str = ""
        title: str = ""
        doc_id: str = ""

    @app.post("/api/filing/recommend")
    def recommend(r: Rec, user: str = Depends(current_user)):
        need_filing(user)
        text, title, dept, ref = r.text, r.title, "", ""
        if r.doc_id:
            d = store.get(user, r.doc_id)
            if not d: raise HTTPException(404, "not found")
            text, title, dept, ref = d.text, d.title_en + " " + d.title_ar, d.dept, d.id
        p = filing.recommend(text, title, dept)
        audit.log(kind="filing_recommend", user=user, doc_ref=ref, proposal=p and p["proposal_id"])
        if not p: raise HTTPException(422, "no category matched - manual filing needed")
        p.update(doc_ref=ref, title=(title or text[:60]).strip(), submitted_by=store.users[user]["name"], submitted_by_id=user)
        filing.save()
        return p

    def pub_prop(p):
        """Never expose the server-side storage name of an uploaded file."""
        f = p.get("file")
        return {**p, "file": {k: v for k, v in f.items() if k != "stored"}} if f else p

    @app.post("/api/filing/upload")
    async def upload(file: UploadFile = File(...), title: str = Form(""), text: str = Form(""), user: str = Depends(current_user)):
        need_filing(user)
        name = re.sub(r"[^\w.\- ]", "_", Path(file.filename or "upload").name)[:80]
        ext = Path(name).suffix.lower()
        if ext not in ALLOWED: raise HTTPException(415, "Upload a PDF, Word (.docx) or text (.txt) file.")
        raw = await file.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES: raise HTTPException(413, "File is larger than 5 MB.")
        if not raw or not sniff_ok(ext, raw): raise HTTPException(415, "The file content does not match its type.")
        try: body = extract_text(ext, raw)
        except Exception: body = ""
        readable = len(body.strip()) >= 20
        uploads.mkdir(parents=True, exist_ok=True)
        stored = secrets.token_hex(12) + ext
        (uploads / stored).write_bytes(raw)
        meta = {"name": name, "size": len(raw), "uploaded_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "readable": readable, "stored": stored}
        desc = (body + "\n" + text).strip()
        p = filing.recommend(desc, title or Path(name).stem, "") if (readable or text.strip() or title.strip()) else None
        if not p: p = filing.unreadable(title, user, meta)       # nothing readable and no description: no guess
        p.update(doc_ref="", title=(title or Path(name).stem).strip(), submitted_by=store.users[user]["name"], submitted_by_id=user, file=meta)
        filing.save()
        audit.log(kind="filing_upload", user=user, file=name, size=len(raw), sha256=hashlib.sha256(raw).hexdigest(), readable=readable, proposal=p["proposal_id"])
        return pub_prop(p)

    @app.get("/api/filing/proposals/{pid}/file")
    def proposal_file(pid: str, user: str = Depends(current_user)):
        p = filing.proposals.get(pid)
        ok = bool(p and p.get("file") and (is_reviewer(user) or p.get("submitted_by_id") == user))   # sender or reviewer only
        audit.log(kind="open_upload", user=user, proposal=pid, allowed=ok)
        if not ok: raise HTTPException(404, "not found")
        f = p["file"]
        return FileResponse(uploads / f["stored"], filename=f["name"], media_type="application/octet-stream", headers={"X-Content-Type-Options": "nosniff"})

    @app.get("/api/filing/proposals")
    def proposals(user: str = Depends(current_user)):
        """Reviewers see everything waiting; other staff see only their own suggestions."""
        need_filing(user)
        ps = [p for p in filing.proposals.values() if is_reviewer(user) or p.get("submitted_by_id") == user]
        return [pub_prop(p) for p in sorted(ps, key=lambda p: p["status"] != "PENDING_APPROVAL")]

    class Dec(BaseModel):
        proposal_id: str
        action: str
        override_category: str = ""

    @app.post("/api/filing/decision")
    def decision(d: Dec, user: str = Depends(current_user)):
        if "reviewer" not in store.users[user]["roles"]:
            audit.log(kind="filing_denied", user=user, proposal=d.proposal_id)
            raise HTTPException(403, "only a reviewer can approve, override or reject")
        try:
            e = filing.decide(d.proposal_id, user, d.action, d.override_category, filing.proposals.get(d.proposal_id, {}).get("doc_ref", ""))
        except (KeyError, ValueError) as ex:
            raise HTTPException(400, str(ex))
        audit.log(kind="filing_decision", user=user, **{k: v for k, v in e.items() if k not in ("ts", "reviewer")})
        return e

    @app.get("/api/audit")
    def get_audit(user: str = Depends(current_user)):
        if "reviewer" not in store.users[user]["roles"]: raise HTTPException(403, "reviewer only")
        return audit.read()

    return app


app = create_app()
