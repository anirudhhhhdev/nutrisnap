# Changes since `main`

One commit per item; `git log main..cleanup-2026-12` is the full list.

- 1 January: `fastapi` 0.170.1, fonts and `oxlint` 1.100 released (pull request #13) and tested live
- 1 January: sign-in was down again after a password change in Atlas; the API now has its own restricted database user
- 31 December: library updates released (pull request #9) and tested live; `tokenizers` stays at 0.23, because 1.0 breaks recognition
- 31 December: sign-in was down for part of the evening: the password in Atlas had been changed but not in Render. Repaired by the owner
- 30 December: **released** (pull request #3) and tested live
- 30 December: database login repaired by the owner; the image build now fails if the model can't load (the old version broke when `tokenizers` 1.0 came out)
- 30 December: sugar and saturated fat, unknown values, paneer corrected, F1 per dish, damaged-photo test, tablet check, new documents
- 28 December: model trained on licensed photos, new not-food limit, a source for every food, paneer bhurji, thali and resize measurements, final screenshots
- 27 December: README shortened, details moved to docs/MODEL_EVALUATION.md and docs/PROJECT_ARCHITECTURE.md; interview guide; visitors are told apart in production without an extra setting
- 27 December: photo credit on the landing page, repository links, deployment guide (restricted Atlas user, PROXY_SECRET, order of steps), these files
- 26 December: personalisation tuned (B10), demo recording, accessibility scan, API reference
