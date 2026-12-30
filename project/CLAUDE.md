# Working on NutriSnap

Read first: ../NUTRISNAP_PROGRESS.md and ../PROJECT_AUDIT.md, then TASK_TRACKER.md, BLOCKERS.md and `git log`. Check the real state before trusting these notes.

Rules from the owner:
- Never invent or estimate a metric or a nutrition value. README numbers come from scripts whose output is in `experiments/results/`.
- Reproduce a bug first, with a failing test where possible. One commit per fix. Never skip or weaken a test.
- Work on the branch `cleanup-2026-12` (pull request #3). Never rewrite or force-push history.
- Ask before: spending money, deleting or overwriting production data, making anything public, DNS changes, a licence decision (B8), an email provider (A10), IFCT data (B5).
- Never write a secret into a file, a log or a chat. Names of variables only.
- Explain changes in simple words: the owner is a beginner.

Checks (from the repository root):
```
backend/.venv/bin/ruff check .
cd backend && .venv/bin/python -m pytest -q        # needs MongoDB on localhost:27017
cd frontend && npm run lint && npm test && npm run build
PYTHON=$PWD/backend/.venv/bin/python E2E_CHROMIUM=<chromium> bash e2e/run_e2e.sh
```
