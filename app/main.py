import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from .answer import answer
from .audit import Audit
from .filing import Filing
from .search import blocked_probe, search
from .store import Store, DATA

STATIC = Path(__file__).parent / "static"


def create_app(data=DATA, audit_path=None, filing_log=None):
    app = FastAPI(title="CAVT AI Documentation Officer (prototype, synthetic data)")
    store = Store(data); audit = Audit(audit_path or Path(data) / "audit.jsonl"); filing = Filing(data, filing_log)

    class Ask(BaseModel):
        user: str
        q: str

    def need_user(u):
        if u not in store.users:
            raise HTTPException(401, "unknown user")

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/users")
    def users():
        return store.users

    @app.post("/api/ask")
    def ask(a: Ask):
        need_user(a.user); t0 = time.perf_counter()
        r = answer(store, a.user, a.q)
        r["ms"] = round((time.perf_counter() - t0) * 1000, 1)
        blocked = blocked_probe(store, a.user, a.q)
        audit.log(kind="ask", user=a.user, query=a.q, returned=[c["id"] for c in r["citations"]], found=r["found"], blocked_matches=len(blocked), blocked_ids=blocked)
        return r

    @app.get("/api/search")
    def api_search(user: str, q: str):
        need_user(user); t0 = time.perf_counter()
        r = search(store, user, q)
        out = {"total": r["total"], "ms": round((time.perf_counter() - t0) * 1000, 1),
               "results": [{**h["doc"].public(), "snippet": h["snippet"], "score": h["score"]} for h in r["hits"]]}
        blocked = blocked_probe(store, user, q)
        audit.log(kind="search", user=user, query=q, returned=[x["id"] for x in out["results"]], blocked_matches=len(blocked), blocked_ids=blocked)
        return out

    @app.get("/api/doc/{doc_id}")
    def doc(doc_id: str, user: str):
        need_user(user)
        d = store.get(user, doc_id)
        audit.log(kind="open", user=user, doc=doc_id, allowed=bool(d))
        if not d:
            raise HTTPException(404, "not found")          # identical for 'missing' and 'forbidden'
        txt = d.text or "[scanned document - OCR not run yet; content unavailable]"
        return PlainTextResponse(f"{d.title_en} | {d.title_ar}\nstatus={d.status} version={d.version} source={d.source} path={d.path}\n\n{txt}")

    class Rec(BaseModel):
        user: str
        text: str = ""
        title: str = ""
        doc_id: str = ""

    @app.post("/api/filing/recommend")
    def recommend(r: Rec):
        need_user(r.user)
        text, title, dept, ref = r.text, r.title, "", ""
        if r.doc_id:
            d = store.get(r.user, r.doc_id)
            if not d: raise HTTPException(404, "not found")
            text, title, dept, ref = d.text, d.title_en + " " + d.title_ar, d.dept, d.id
        p = filing.recommend(text, title, dept)
        audit.log(kind="filing_recommend", user=r.user, doc_ref=ref, proposal=p and p["proposal_id"])
        if not p: raise HTTPException(422, "no category matched - manual filing needed")
        p["doc_ref"] = ref
        return p

    class Dec(BaseModel):
        user: str
        proposal_id: str
        action: str
        override_category: str = ""

    @app.post("/api/filing/decision")
    def decision(d: Dec):
        need_user(d.user)
        if "reviewer" not in store.users[d.user]["roles"]:
            audit.log(kind="filing_denied", user=d.user, proposal=d.proposal_id)
            raise HTTPException(403, "only a reviewer can approve, override or reject")
        try:
            e = filing.decide(d.proposal_id, d.user, d.action, d.override_category, filing.proposals.get(d.proposal_id, {}).get("doc_ref", ""))
        except (KeyError, ValueError) as ex:
            raise HTTPException(400, str(ex))
        audit.log(kind="filing_decision", user=d.user, **{k: v for k, v in e.items() if k not in ("ts", "reviewer")})
        return e

    @app.get("/api/audit")
    def get_audit(user: str):
        need_user(user)
        if "reviewer" not in store.users[user]["roles"]: raise HTTPException(403, "reviewer only")
        return audit.read()

    return app


app = create_app()
