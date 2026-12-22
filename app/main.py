import time
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from .answer import answer
from .audit import Audit
from .auth import COOKIE, TTL, Sessions, authenticate
from .filing import Filing
from .search import blocked_probe, search
from .store import Store, DATA

STATIC = Path(__file__).parent / "static"


def create_app(data=DATA, audit_path=None, filing_log=None):
    app = FastAPI(title="CAVT AI Documentation Officer (prototype, synthetic data)")
    store = Store(data); audit = Audit(audit_path or Path(data) / "audit.jsonl"); filing = Filing(data, filing_log)

    sessions = Sessions()

    def current_user(request: Request) -> str:
        """The ONLY source of identity: the server-side session. Nothing the browser sends names a user."""
        acct = sessions.account(request.cookies.get(COOKIE))
        if acct not in store.users:
            raise HTTPException(401, "sign in required")
        return acct

    def profile(u):
        v = store.users[u]
        return {"staff_id": v["staff_id"], "name": v["name"], "roles": v["roles"]}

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
        text, title, dept, ref = r.text, r.title, "", ""
        if r.doc_id:
            d = store.get(user, r.doc_id)
            if not d: raise HTTPException(404, "not found")
            text, title, dept, ref = d.text, d.title_en + " " + d.title_ar, d.dept, d.id
        p = filing.recommend(text, title, dept)
        audit.log(kind="filing_recommend", user=user, doc_ref=ref, proposal=p and p["proposal_id"])
        if not p: raise HTTPException(422, "no category matched - manual filing needed")
        p["doc_ref"] = ref
        return p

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
