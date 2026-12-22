# CAVT AI Documentation Officer: prototype (synthetic data only)

```
pip install -r requirements.txt
python tools/generate_data.py        # rebuilds 112 synthetic records (deterministic)
python -m pytest -q -s               # 18 tests, includes 3-concurrent-user timing
python -m uvicorn app.main:app --port 8000   # open http://localhost:8000
```
Demo questions are buttons on the page. Switch "Acting as" between guest, staff, hr, reviewer to see permissions; only `reviewer` can approve filing or read the audit log.

Layout: `app/` (textproc, store, search, answer, filing, audit, main), `data/` (manifest.csv, sources/, filing_guide.json), `tests/`, `docs/`.
See docs/requirements_checklist.md and docs/architecture.md.
