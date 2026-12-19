# Baseline, 2026-12-19 (before the cleanup-2026-12 branch)

Commit `5437d3e` (main). Measured in a Linux container: Python 3.11.x venv, MongoDB 7 in Docker, Node 22.

## Backend

`python -m scripts.download_models` → `vision_model_int8.onnx sha256 167c5642b6126bb8`
(matches `vision_sha256` in `artifacts/recognizer.json` and `artifacts/selfcheck.json`).

`pip install -r requirements-dev.txt` (unpinned `>=` ranges) resolved `tokenizers==1.0.0`, and then:

```
9 failed, 49 passed
AttributeError: 'tokenizers.Tokenizer' object has no attribute 'encode'   (app/ml/clip_model.py:143)
```

So with today's unpinned requirements every model test fails. Because the Docker image runs
`pip install -r requirements.txt` on every build, **a redeploy of main today would ship an API whose
recognition is disabled** (`/api/health` → `degraded`, `/api/recognize` → 503). This is a concrete
reason for A12 (pinned lock file).

With `tokenizers==0.23.3` (the last 0.x release):

```
58 passed in 8.7s   (0 skipped: models downloaded)
1 warning: PytestDeprecationWarning: asyncio_default_fixture_loop_scope is unset
(with -W default also: ResourceWarning, unclosed MongoClient in tests/conftest.py teardown)
```

Other resolved versions: fastapi 0.168.3, starlette 1.11.2, pydantic 2.14.4, motor 3.7.1,
pymongo 4.20.3, bcrypt 5.1.0, onnxruntime 1.32.0, onnx 1.24.0, numpy 2.4.6, scikit-learn 1.9.1.

## Frontend

| Check | Result |
|---|---|
| `npm ci && npm run build` | passes (JS 331.52 kB, gzip 103.20 kB) |
| `npm test` | 21 passed |
| `npx oxlint` | 7 warnings: no-unused-expressions `lib/api.ts`; set-state-in-effect in `lib/photo.ts`, `lib/auth.tsx`, `components/FoodSearch.tsx`, `pages/Diary.tsx`, `pages/Trends.tsx`; only-export-components `components/PortionControl.tsx` |
| `npm audit` | 7 vulnerabilities (2 moderate, 4 high, 1 critical): vite 8.3.0–8.3.6 (critical, launch-editor on Windows), react-router(-dom) ≤ 7.18.4, undici 8.0–8.12.1, source-map-js 1.0–1.2.1 |

## Live (checked 2026-12-19)

- `GET /api/health` (warm) → `{"status":"ok","db":"connected","model_loaded":true,"model_error":null,"jwt_secret_ephemeral":false}`.
  Internal details are public (A11).
- Demo login via the Vercel proxy works. `GET /api/meals?date=2026-12-19` → all totals 0. The newest
  demo meal (`/api/meals/history?limit=1`) is dated **2026-09-17** (A1 confirmed).
