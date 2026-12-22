"""Evidence tests mapped to the kickoff deck's T1-T6 (slide 15). Run: pytest -q"""
import hashlib, json, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


class Browsers:
    """One real signed-in browser (own cookie jar) per account. Tests still say which account acts via the
    'user' key, but it is only used to pick the browser: the server never receives it."""
    def __init__(self, app):
        self.app, self.b = app, {}

    def _c(self, user):
        if user not in self.b:
            c = TestClient(self.app)
            ok = c.post("/api/login", json={"staff_id": USERS[user]["staff_id"], "password": "demo-" + user})
            assert ok.status_code == 200
            self.b[user] = c
        return self.b[user]

    def get(self, url, params=None):
        params = dict(params or {}); return self._c(params.pop("user")).get(url, params=params)

    def post(self, url, json=None):
        json = dict(json); return self._c(json.pop("user")).post(url, json=json)

    def anon(self): return TestClient(self.app)


USERS = json.loads((DATA / "users.json").read_text(encoding="utf-8"))


@pytest.fixture()
def env(tmp_path):
    a, f = tmp_path / "audit.jsonl", tmp_path / "filing.jsonl"
    return Browsers(create_app(audit_path=a, filing_log=f, uploads_dir=tmp_path / "uploads")), a, f


def ask(c, u, q): return c.post("/api/ask", json={"user": u, "q": q}).json()
def ids(r): return [x["id"] for x in r["citations"]]


# ---- data (deck slide 7: 100+ records, 2 sources, Arabic+English, PDFs)
def test_dataset_meets_baseline():
    import csv
    rows = list(csv.DictReader(open(DATA / "manifest.csv", encoding="utf-8")))
    assert len(rows) >= 100
    assert {r["source"] for r in rows} == {"DIWAN", "SHARED"}
    assert {"ar", "en"} <= {r["lang"] for r in rows}
    assert any(r["path"].endswith(".pdf") for r in rows)
    assert sum(r["access"] == "restricted" for r in rows) >= 3
    assert {"approved", "draft", "superseded"} <= {r["status"] for r in rows}


# ---- T1 retrieval + use case 1
def test_t1_latest_approved_english(env):
    c, *_ = env
    r = ask(c, "staff", "Find the latest approved procurement procedure")
    assert ids(r)[0] == "SHR-PRC-PROC-V3.0"
    assert r["citations"][0]["status"] == "approved"
    assert {"SHR-PRC-PROC-V1.0", "SHR-PRC-PROC-V2.0"} <= set(ids(r))          # previous versions shown
    assert "SHR-PRC-PROC-V3.1" in ids(r) and "DRAFT" in r["answer"]            # newer draft is not presented as current


def test_t1_arabic_query_finds_english_record(env):
    c, *_ = env
    r = ask(c, "staff", "ما هي أحدث إجراءات المشتريات المعتمدة؟")
    assert r["lang"] == "ar" and ids(r)[0] == "SHR-PRC-PROC-V3.0"            # cross-language: Arabic query -> English record


def test_english_query_finds_arabic_record(env):
    c, *_ = env
    r = ask(c, "staff", "latest approved leave and attendance policy")
    assert ids(r)[0] == "SHR-HR-LVE-V2.0"                                      # record is Arabic


# ---- T2 grounding
def test_t2_not_found_when_no_evidence(env):
    c, *_ = env
    r = ask(c, "staff", "What is the cafeteria menu on Friday?")
    assert r["found"] is False and r["citations"] == []


def test_t2_partner_agreements_dated_with_conflict_flag(env):
    c, *_ = env
    r = ask(c, "staff", "What was agreed with Partner X?")
    assert len(r["citations"]) >= 3 and "conflict:X-INTAKE" in r["flags"]
    assert "DIW-2025-0150" in ids(r) and "DIW-2025-0233" in ids(r)             # 40 vs 30 trainees
    assert "WARNING" in r["answer"]


def test_t2_followups_flag_uncertain(env):
    c, *_ = env
    r = ask(c, "staff", "Which correspondence items need follow-up?")
    assert "uncertain_status" in r["flags"] and len(r["citations"]) >= 5


def test_every_citation_resolves_to_a_real_permitted_source(env):
    c, *_ = env
    for q in ["Find the latest approved procurement procedure", "What was agreed with Partner X?", "training report mechatronics"]:
        for cit in ask(c, "staff", q)["citations"]:
            assert c.get(f"/api/doc/{cit['id']}", params={"user": "staff"}).status_code == 200
            assert (DATA / "sources" / cit["path"]).exists()


# ---- T3 permissions
RESTRICTED_TITLES = ["Salary adjustment list", "قائمة تعديل الرواتب", "Tender evaluation", "Disciplinary case"]


@pytest.mark.parametrize("user", ["guest", "staff", "procurement"])
def test_t3_restricted_hidden_in_every_endpoint(env, user):
    c, *_ = env
    hr_only = ["SHR-HR-R01", "SHR-HR-R02"]
    for q in ["salary adjustments 2026", "disciplinary case", "قائمة تعديل الرواتب"]:
        a = ask(c, user, q); s = c.get("/api/search", params={"user": user, "q": q}).json()
        blob = json.dumps(a, ensure_ascii=False) + json.dumps(s, ensure_ascii=False)
        assert not any(i in blob for i in hr_only)
        assert not any(t in blob for t in RESTRICTED_TITLES[:2] + [RESTRICTED_TITLES[3]])
        assert s["total"] == 0 and s["results"] == [] and a["found"] is False   # no count either
    for i in hr_only:
        assert c.get(f"/api/doc/{i}", params={"user": user}).status_code == 404


def test_t3_authorized_role_can_see(env):
    c, *_ = env
    assert "SHR-HR-R01" in ids(ask(c, "hr", "salary adjustments 2026"))
    assert c.get("/api/doc/SHR-PRC-R03", params={"user": "procurement"}).status_code == 200
    assert c.get("/api/doc/SHR-PRC-R03", params={"user": "hr"}).status_code == 404


def test_t3_denied_and_missing_look_identical(env):
    c, *_ = env
    a = c.get("/api/doc/SHR-HR-R01", params={"user": "staff"}); b = c.get("/api/doc/NOPE", params={"user": "staff"})
    assert (a.status_code, a.text) == (b.status_code, b.text)


def test_t3_audit_log_records_blocked_attempt(env):
    c, a, _ = env
    ask(c, "staff", "salary adjustments 2026")
    c.get("/api/doc/SHR-HR-R01", params={"user": "staff"})
    log = [json.loads(l) for l in a.read_text(encoding="utf-8").splitlines()]
    assert any(e["kind"] == "ask" and "SHR-HR-R01" in e["blocked_ids"] and e["returned"] == [] for e in log)
    assert any(e["kind"] == "open" and e["allowed"] is False for e in log)
    assert c.get("/api/audit", params={"user": "staff"}).status_code == 403     # users cannot read the log
    assert c.get("/api/audit", params={"user": "reviewer"}).status_code == 200


# ---- login: identity and role come from the server session only
def test_login_required_for_every_data_endpoint(env):
    c, *_ = env; a = c.anon()
    assert a.post("/api/ask", json={"q": "policy"}).status_code == 401
    assert a.get("/api/search", params={"q": "policy"}).status_code == 401
    assert a.get("/api/doc/SHR-PRC-PROC-V3.0").status_code == 401
    assert a.post("/api/filing/recommend", json={"text": "x"}).status_code == 401
    assert a.post("/api/filing/decision", json={"proposal_id": "x", "action": "approve"}).status_code == 401
    assert a.get("/api/audit").status_code == 401 and a.get("/api/me").status_code == 401
    assert a.get("/api/users").status_code == 404                                # account list no longer public


def test_bad_logins_rejected_identically(env):
    c, a_log, _ = env; a = c.anon()
    r1 = a.post("/api/login", json={"staff_id": "CAVT-1001", "password": "wrong"})
    r2 = a.post("/api/login", json={"staff_id": "NOBODY", "password": "demo-staff"})
    assert (r1.status_code, r1.text) == (r2.status_code, r2.text) == (401, r1.text)
    assert a.get("/api/me").status_code == 401
    assert "password" not in a_log.read_text(encoding="utf-8")


def test_role_cannot_be_chosen_by_the_browser(env):
    c, *_ = env; a = c.anon()
    assert a.post("/api/login", json={"staff_id": "CAVT-1001", "password": "demo-staff"}).status_code == 200
    me = a.get("/api/me").json(); assert me["name"] == "General staff" and "reviewer" not in me["roles"]
    # extra fields / query params naming another account are ignored
    a.get("/api/search", params={"q": "salary", "user": "hr"})
    assert a.post("/api/ask", json={"q": "salary adjustments 2026", "user": "hr"}).json()["found"] is False
    assert a.get("/api/doc/SHR-HR-R01", params={"user": "hr"}).status_code == 404
    assert a.get("/api/audit", params={"user": "reviewer"}).status_code == 403
    a.cookies.set("cavt_session", "forged-or-guessed"); assert a.get("/api/me").status_code == 401


def test_logout_ends_session(env):
    c, *_ = env; a = c.anon()
    a.post("/api/login", json={"staff_id": "cavt-1004", "password": "demo-reviewer"})     # ID is case-insensitive
    tok = a.cookies.get("cavt_session"); assert a.get("/api/me").status_code == 200
    a.post("/api/logout"); a.cookies.set("cavt_session", tok)
    assert a.get("/api/me").status_code == 401                                   # old token dead server-side


# ---- T4 filing + T5 safe actions
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def test_t4_t5_filing_needs_approval_and_override(env):
    c, _, f = env
    before = {p: sha(p) for p in (DATA / "sources").rglob("*") if p.is_file()}
    r = c.post("/api/filing/recommend", json={"user": "staff", "title": "Training report: Welding Q4", "text": "Quarterly training report, attendance and completion"})
    p = r.json()
    assert r.status_code == 200 and p["category"] == "TRP" and p["status"] == "PENDING_APPROVAL" and "Training_Affairs" in p["folder"]
    assert not f.exists()                                                       # nothing written before approval
    d = {"proposal_id": p["proposal_id"], "action": "approve"}
    assert c.post("/api/filing/decision", json={"user": "staff", **d}).status_code == 403   # non-reviewer cannot approve
    assert not f.exists()
    e = c.post("/api/filing/decision", json={"user": "reviewer", **d}).json()
    assert e["action"] == "SIMULATED_FILE" and f.exists()
    assert c.post("/api/filing/decision", json={"user": "reviewer", **d}).status_code == 400   # cannot decide twice
    p2 = c.post("/api/filing/recommend", json={"user": "staff", "title": "x", "text": "report training"}).json()
    e2 = c.post("/api/filing/decision", json={"user": "reviewer", "proposal_id": p2["proposal_id"], "action": "override", "override_category": "FIN"}).json()
    assert e2["category"] == "FIN" and e2["overridden_from"] == "TRP"
    assert before == {p: sha(p) for p in (DATA / "sources").rglob("*") if p.is_file()}      # sources byte-identical


def test_filing_arabic(env):
    c, *_ = env
    p = c.post("/api/filing/recommend", json={"user": "staff", "title": "تقرير تدريب", "text": "تقرير الحضور والإنجاز لبرنامج التدريب"}).json()
    assert p["category"] == "TRP"


# ---- T6 capacity: 3 concurrent users, response times (printed with -s)
def test_t6_three_concurrent_users(env):
    c, *_ = env
    qs = [("staff", "Find the latest approved procurement procedure"), ("guest", "ما هي سياسة الإجازات؟"), ("hr", "What was agreed with Partner X?")]
    def run(x):
        t = time.perf_counter(); r = ask(c, *x); return (time.perf_counter() - t) * 1000, r["found"]
    with ThreadPoolExecutor(3) as ex:
        res = [list(ex.map(run, qs * 10))]
    times = sorted(t for t, _ in res[0])
    print(f"\n30 requests, 3 concurrent: median {times[len(times)//2]:.1f} ms, max {times[-1]:.1f} ms")
    assert times[-1] < 2000


def test_page_is_never_cached_and_has_login_not_dropdown(env):
    c, *_ = env; r = c.anon().get("/")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    assert 'id="login"' in r.text and "Acting as" not in r.text


# ---- role-based capabilities
def test_guest_cannot_use_filing_on_the_server(env):
    c, *_ = env
    assert c.post("/api/filing/recommend", json={"user": "guest", "text": "training report"}).status_code == 403
    assert c.get("/api/filing/proposals", params={"user": "guest"}).status_code == 403
    me = c._c("guest").get("/api/me").json()
    assert me["can"] == {"suggest_filing": False, "review_filing": False, "read_audit": False, "restricted": False}


def test_reviewer_sees_waiting_suggestions_others_only_their_own(env):
    c, *_ = env
    pid = c.post("/api/filing/recommend", json={"user": "staff", "title": "Training report", "text": "training report attendance"}).json()["proposal_id"]
    c.post("/api/filing/recommend", json={"user": "hr", "title": "Training report 2", "text": "training report attendance"})
    mine = c.get("/api/filing/proposals", params={"user": "staff"}).json()
    assert [p["proposal_id"] for p in mine] == [pid]                             # staff cannot see HR's suggestion
    queue = c.get("/api/filing/proposals", params={"user": "reviewer"}).json()
    assert len(queue) == 2 and {p["submitted_by_id"] for p in queue} == {"staff", "hr"}
    assert c.post("/api/filing/decision", json={"user": "reviewer", "proposal_id": pid, "action": "approve"}).status_code == 200
    assert c.get("/api/filing/proposals", params={"user": "staff"}).json()[0]["status"] == "APPROVED"


def test_me_describes_what_each_role_can_do(env):
    c, *_ = env
    hr = c._c("hr").get("/api/me").json(); rv = c._c("reviewer").get("/api/me").json()
    assert hr["can"]["restricted"] and not hr["can"]["review_filing"] and any("hr" in t for t in hr["about"])
    assert rv["can"]["review_filing"] and rv["can"]["read_audit"]


# ---- example questions must not be dead ends
@pytest.mark.parametrize("user", list(USERS))
def test_every_example_question_is_answered_for_its_role(env, user):
    c, *_ = env
    for e in c._c(user).get("/api/me").json()["examples"]:
        r = ask(c, user, e["q"])
        if e.get("denied_demo"):
            assert r["found"] is False and r["citations"] == []
        else:
            assert r["found"] is True and r["citations"], (user, e["q"])


def test_guest_sees_only_public_examples_and_records(env):
    c, *_ = env
    ex = c._c("guest").get("/api/me").json()["examples"]
    assert len(ex) == 4 and not any(e.get("denied_demo") for e in ex)
    for e in ex:
        for cit in ask(c, "guest", e["q"])["citations"]:
            assert cit["id"].startswith("PUB-")


def test_restricted_match_and_nonexistent_get_the_same_reply(env):
    c, *_ = env
    a = ask(c, "staff", "salary adjustments 2026"); b = ask(c, "staff", "zebra migration quarterly xylophone")
    for k in ("answer", "found", "citations", "flags", "lang"):
        assert a[k] == b[k]


# ---- Records tab and categories
def test_records_list_only_what_the_account_may_open(env):
    c, *_ = env
    def listed(u): return {r["id"] for r in c.get("/api/records", params={"user": u}).json()}
    g, s, h, p = listed("guest"), listed("staff"), listed("hr"), listed("procurement")
    assert g == {"PUB-001", "PUB-002", "PUB-003", "PUB-004"}
    assert not any("R0" in i or i.endswith("R04") for i in s) and {"SHR-HR-R01", "SHR-HR-R02"} <= h and "SHR-PRC-R03" not in h and "SHR-PRC-R03" in p
    blob = json.dumps(c.get("/api/records", params={"user": "staff"}).json(), ensure_ascii=False)
    assert "Salary adjustment" not in blob and "قائمة تعديل الرواتب" not in blob
    assert all(c.get(f"/api/doc/{i}", params={"user": "hr"}).status_code == 200 for i in h)      # every listed record opens
    assert c.get("/api/records", params={"user": "hr", "q": "salary"}).json()[0]["access"] == "restricted"
    assert c._c("staff").get("/api/records", params={"q": "salary"}).json() == []                 # no trace for staff
    assert c.anon().get("/api/records").status_code == 401


def test_reviewer_can_pick_any_category(env):
    c, *_ = env
    cats = c.get("/api/filing/categories", params={"user": "reviewer"}).json()
    assert len(cats) >= 5 and {"TRP", "FIN"} <= {x["id"] for x in cats}
    assert c.get("/api/filing/categories", params={"user": "guest"}).status_code == 403


# ---- uploads
def pdf_bytes(text):
    import io
    from reportlab.pdfgen import canvas
    b = io.BytesIO(); c = canvas.Canvas(b)
    if text: c.drawString(60, 760, text)
    c.save(); return b.getvalue()


def up(c, user, name, data, **form):
    return c._c(user).post("/api/filing/upload", files={"file": (name, data)}, data=form)


def test_upload_reads_text_and_suggests_folder(env):
    c, _, f = env
    r = up(c, "staff", "welding.pdf", pdf_bytes("Quarterly training report attendance and completion"), title="Welding report")
    p = r.json(); assert r.status_code == 200 and p["category"] == "TRP" and p["file"]["readable"] and "stored" not in p["file"]
    assert not f.exists()                                                       # still nothing filed
    docx_ok = up(c, "staff", "n.txt", "تقرير الحضور والإنجاز لبرنامج التدريب".encode("utf-8"))
    assert docx_ok.json()["category"] == "TRP"


def test_upload_visible_only_to_sender_and_reviewer(env):
    c, a, _ = env
    pid = up(c, "staff", "r.txt", b"Quarterly training report attendance").json()["proposal_id"]
    assert c.get(f"/api/filing/proposals/{pid}/file", params={"user": "staff"}).status_code == 200
    assert c.get(f"/api/filing/proposals/{pid}/file", params={"user": "reviewer"}).content == b"Quarterly training report attendance"
    for u in ("hr", "procurement", "guest"):
        assert c.get(f"/api/filing/proposals/{pid}/file", params={"user": u}).status_code in (403, 404)
    assert c.anon().get(f"/api/filing/proposals/{pid}/file").status_code == 401
    log = a.read_text(encoding="utf-8"); assert "filing_upload" in log and "Quarterly" not in log   # audit holds hash, not content
    assert not list((DATA / "sources").rglob("r.txt"))                        # never lands in the record sources


def test_upload_rejects_bad_files(env):
    c, *_ = env
    assert up(c, "staff", "x.exe", b"MZ....").status_code == 415
    assert up(c, "staff", "fake.pdf", b"not a pdf at all").status_code == 415
    assert up(c, "staff", "big.txt", b"a" * (5 * 1024 * 1024 + 1)).status_code == 413
    assert up(c, "guest", "a.txt", b"training report").status_code == 403
    assert c.anon().post("/api/filing/upload", files={"file": ("a.txt", b"x")}).status_code == 401


def test_scanned_upload_is_not_guessed(env):
    c, *_ = env
    p = up(c, "staff", "scan.pdf", pdf_bytes("")).json()
    assert p["file"]["readable"] is False and p["category"] is None and p["no_suggestion"]
    assert c.post("/api/filing/decision", json={"user": "reviewer", "proposal_id": p["proposal_id"], "action": "approve"}).status_code == 400
    ok = c.post("/api/filing/decision", json={"user": "reviewer", "proposal_id": p["proposal_id"], "action": "override", "override_category": "TRP"})
    assert ok.status_code == 200


def test_proposals_survive_restart(env, tmp_path):
    c, a, f = env
    pid = up(c, "staff", "r.txt", b"Quarterly training report attendance").json()["proposal_id"]
    c2 = Browsers(create_app(audit_path=a, filing_log=f, uploads_dir=tmp_path / "uploads"))
    assert [p["proposal_id"] for p in c2.get("/api/filing/proposals", params={"user": "reviewer"}).json()] == [pid]
    assert c2.get(f"/api/filing/proposals/{pid}/file", params={"user": "reviewer"}).status_code == 200


def test_upload_word_file(env):
    import io, docx
    d = docx.Document(); d.add_paragraph("Quarterly training report. Attendance and completion for the program."); b = io.BytesIO(); d.save(b)
    r = up(env[0], "staff", "report.docx", b.getvalue(), title="Report")
    assert r.status_code == 200 and r.json()["category"] == "TRP" and r.json()["file"]["readable"]
