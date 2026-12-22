# CAVT AI Documentation Officer: prototype (synthetic data only)

```
pip install -r requirements.txt
python tools/generate_data.py        # rebuilds 116 synthetic records (4 public) (deterministic)
python -m pytest -q -s               # all tests, includes 3-concurrent-user timing
python -m uvicorn app.main:app --port 8000   # open http://localhost:8000
```
Sign in at the login page with a staff ID (dummy accounts, password = `demo-<account>`):

| Staff ID | Account | Password | Can do |
|---|---|---|---|
| CAVT-1000 | guest | demo-guest | public records only |
| CAVT-1001 | staff | demo-staff | public + internal |
| CAVT-1002 | procurement | demo-procurement | + restricted procurement records |
| CAVT-1003 | hr | demo-hr | + restricted HR records |
| CAVT-1004 | reviewer | demo-reviewer | approve/override/reject filing, read audit log |

The server decides the role from the signed-in session; the browser never sends a role or user name. Real CAVT single sign-on is out of scope for the prototype (`app/auth.py` is the one module to replace).

Layout: `app/` (textproc, store, search, answer, filing, audit, main), `data/` (manifest.csv, sources/, filing_guide.json), `tests/`, `docs/`.
See docs/requirements_checklist.md and docs/architecture.md.
