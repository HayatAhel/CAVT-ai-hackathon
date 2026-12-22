# CAVT AI Documentation Officer: prototype (synthetic data only)

A bilingual (Arabic/English) assistant that searches sample DIWAN and shared-folder records, answers with citations, respects who is allowed to see what, and suggests where to file a document. A human reviewer approves before anything is "filed" (simulated). All data is dummy.

## 1. What you need
- **Python 3.10 or newer** (check with `python --version`; on Mac/Linux it may be `python3`). Get it from https://www.python.org/downloads/ (on Windows tick "Add python.exe to PATH" in the installer).
- **Git** (https://git-scm.com/downloads).

## 2. First-time setup

### Windows (PowerShell)
```powershell
git clone https://github.com/HayatAhel/CAVT-ai-hackathon.git
cd CAVT-ai-hackathon
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```
If PowerShell says "running scripts is disabled", run this once and activate again:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
(In Command Prompt use `.venv\Scripts\activate.bat` instead.)

### Mac / Linux (Terminal)
```bash
git clone https://github.com/HayatAhel/CAVT-ai-hackathon.git
cd CAVT-ai-hackathon
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

A *venv* is a private folder of Python packages for this project, so it does not clash with other projects. Your prompt shows `(.venv)` when it is active. Do the `activate` step again every time you open a new terminal.

## 3. Run the app
```
python -m uvicorn app.main:app --port 8000
```
Open http://localhost:8000 in your browser. Stop the server with `Ctrl+C`.
If the page looks old after an update, hard-refresh (`Ctrl+Shift+R`, or `Cmd+Shift+R` on Mac).

## 4. Sign in
Each person signs in with a staff ID. These are dummy accounts:

| Staff ID | Password | Role | What they can do |
|---|---|---|---|
| CAVT-1000 | demo-guest | Guest | Public information only (courses, admission, contact, hours) |
| CAVT-1001 | demo-staff | General staff | Internal records, and suggest where to file a document |
| CAVT-1002 | demo-procurement | Procurement officer | Staff, plus restricted procurement records (tender scores) |
| CAVT-1003 | demo-hr | HR manager | Staff, plus restricted HR records (salaries, disciplinary cases) |
| CAVT-1004 | demo-reviewer | Documentation reviewer | Approve, change or reject filing suggestions; read the audit log |

Try this 2-minute demo:
1. Sign in as **CAVT-1001**. On the *Ask* tab pick an example, press **Ask**, and see the cited sources. Open the *File a document* tab, upload a dummy `.docx`/`.pdf`/`.txt` (or press "Fill in a sample") and send it for review.
2. Sign out (profile icon, top right) and sign in as **CAVT-1004**. The *Review* tab shows the suggestion; open the uploaded file and approve it.
3. Sign in as **CAVT-1003** and open *Records*: the restricted HR records appear. As staff or guest they never do.

How permissions work: the server decides your role from the signed-in session. The browser never sends a role or user name, and hiding a button is only cosmetic, because every request is checked again on the server. Real CAVT single sign-on is out of scope (`app/auth.py` is the one module to replace).

## 5. Run the tests
```
python -m pytest -q
```
All tests should pass. They cover retrieval, grounded answers, permissions, login, filing approval, uploads and 3 concurrent users.

## 6. Good to know
- **Do not upload real documents.** The hackathon allows synthetic or anonymized data only.
- Uploaded files and pending suggestions are saved in `data/uploads/` (ignored by git). Delete that folder to reset them. The audit log is `data/audit.jsonl` and the simulated filing log is `data/filing_log.jsonl` (also ignored).
- The sample data is already in the repository. `tools/generate_data.py` rebuilds it, but it is not needed to run the app and it expects a Linux font path, so **do not run it on Windows**.
- Scanned PDFs are not read (no OCR yet). The app says so instead of guessing.

## 7. Where things are
`app/` code (login in `auth.py`, permissions in `store.py`, filing in `filing.py`, upload reading in `extract.py`, web page in `static/index.html`), `data/` sample records, `tests/`, `docs/`.
See `docs/requirements_checklist.md` and `docs/architecture.md`.
