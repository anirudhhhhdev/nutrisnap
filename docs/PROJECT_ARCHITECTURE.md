# Architecture and design decisions

For an introduction in simple words, start with [HOW_IT_WORKS.md](HOW_IT_WORKS.md). The API is described in [API.md](API.md).

## Architecture

```mermaid
flowchart LR
  subgraph Browser["React (Vite, TS)"]
    Snap[Snap] --> API
    Diary[Diary] --> API
    Trends[Trends] --> API
    Model[Model page] --> API
    API[fetch /api]
  end
  API -->|JWT| FastAPI
  subgraph FastAPI["FastAPI (uvicorn)"]
    R[recognize router] --> P[app/ml/pipeline.FoodRecognizer]
    M[meals / profile / trends / foods routers]
  end
  P --> PRE[preprocess: magic bytes, pixel limit, CLIP transform]
  P --> ENC[clip_model: ONNX vision encoder]
  P --> ZS[zero-shot label matrix .npy cache]
  P --> PR[probe_v1.npz linear probe]
  P --> CAL[recognizer.json: T, thresholds]
  R --> DB[(MongoDB)]
  M --> DB
  DB --- C1[users + profile]
  DB --- C2[foods: text index]
  DB --- C3[meals]
  DB --- C4[photos: thumb + embedding, TTL]
  DB --- C5[corrections: per-user embeddings]
  subgraph Offline
    DS[ml/licensed: openly licensed photos] --> RUN[experiments/run.py]
    RUN --> CAL
    RUN --> PR
    USDA[scripts/usda_verify.py: USDA FDC CSVs] --> F[data/foods.json]
  end
  F --> C2
```

## AI/ML Pipeline

| Stage | What happens | Code |
|---|---|---|
| Input | Upload ≤ 8 MB. Magic bytes must say JPEG/PNG/WebP. The header is checked for ≤ 40 MP before decoding; minimum 32 px per side | `app/ml/preprocess.py` |
| Preprocessing | EXIF rotate → RGB → shortest side 224 (bicubic) → centre crop → CLIP mean/std → NCHW, batch 1 | `preprocess.clip_tensor` |
| Representation | Pretrained CLIP ViT-B/32 vision tower (ONNX, int8 per-channel with reduce_range, quantised by `download_models`) → 512-d L2-normalised embedding; checked at startup against a reference embedding | `app/ml/clip_model.py` |
| Model | (a) Zero-shot: cosine to 189 label embeddings, each the average of 7 prompts, ×100, softmax. (b) Linear probe (logistic regression, 68 classes) that reorders *inside* its classes | `clip_model.py`, `probe.py`, `pipeline.hybrid_log` |
| Post-processing | Per-user kNN over corrected photos (optional). Crop-based multi-item hint. Rule-based quality warnings | `personalize.py`, `pipeline.py` |
| Confidence | Temperature scaling (T = 1.04, fitted on val and cross-validated train photos) | `calibration.py` |
| Decision | `not_food` if food score < 0.95; `uncertain` if confidence < 0.64; otherwise `confident` | `pipeline.FoodRecognizer.analyse` |
| API | `POST /api/recognize` → candidates, `decision`, `confidence`, `calibrated`, `abstain_below`, `quality_warnings`, `photo_id` | `app/recognize.py` |
| UI | Preselects only when confident. Shows the reason when not. Model page shows the model card | `frontend/src/pages/Snap.tsx`, `ModelInfo.tsx` |

## Project Structure

```
backend/
  app/
    main.py            lifespan: indexes, food seeding, model load; /api/health
    auth.py            register/login/me, failed-login rate limit
    config.py          settings (+ JWT placeholder guard)
    foods.py meals.py profile.py trends.py recognize.py   routers
    ml/                preprocess · clip_model · probe · adapter (Tip-Adapter) · calibration · personalize · pipeline
    services/nutrition.py   portions, Mifflin–St Jeor, macro split
  artifacts/           recognizer.json, probe_v1.npz/.json   (small, committed)
  data/                foods.json, usda_mapping.json, usda_verification.json
  ml/                  datasets.py, embeddings.py, fetch_testset.py, class_mapping.json, testset/manifest.json
  scripts/             download_models.py, seed.py, usda_verify.py, expire_old_photos.py
  tests/               pytest tests (they need MongoDB)
experiments/           run.py, bench_latency.py, configs/, results/<run>/, reports/
  compare/             train_cnn.py, compare.py, onnx_bench.py, clip_explain.py, dataset_stats.py
frontend/src/          pages/, components/, lib/ (+ *.test.tsx)
e2e/                   test_e2e.py, run_e2e.sh
data/README.md         dataset sources, licences, hashes
docs/                  HOW_IT_WORKS, PROJECT_ARCHITECTURE, TECHNICAL_DOCUMENTATION, MODEL_EVALUATION, TESTING_REPORT, API, DEPLOYMENT, DATASET, MODEL_CARD, COMPARISON, CLIP, AUDIT, screenshots/
```

## Environment Variables

Set in `backend/.env`:

| Name | Required | Default | Purpose |
|---|---|---|---|
| `ENV` | no | `development` | `production` refuses to start without a real `JWT_SECRET` |
| `JWT_SECRET` | yes in production | – (random per process in development, with a warning) | Signs session tokens; at least 32 characters |
| `JWT_EXPIRE_MINUTES` | no | `10080` | Session length |
| `MONGO_URI` | no | `mongodb://127.0.0.1:27017` | MongoDB connection |
| `MONGO_DB` | no | `nutrisnap` | Database name |
| `CORS_ORIGINS` | no | `http://localhost:5176,http://127.0.0.1:5176` | Allowed browser origins |
| `MAX_UPLOAD_MB` | no | `8` | Upload size limit |
| `ONNX_THREADS` | no | `2` | CPU threads for inference |
| `MODEL_DIR` | no | `backend/models` | ONNX files and label cache |
| `ARTIFACTS_DIR` | no | `backend/artifacts` | Calibration settings and probe |
| `KNN_MEMORY_LIMIT` | no | `500` | Maximum stored corrections used per request |
| `LOGIN_MAX_FAILURES` / `LOGIN_WINDOW_SECONDS` | no | `5` / `300` | Failed-login limit per IP + email |
| `TRUST_PROXY` | no | on in production, otherwise off | Read the visitor's address from `X-Forwarded-For` |
| `PROXY_SECRET` | with Vercel | – | Shared with Vercel; proves that a request came through the website |
| `ADMIN_TOKEN` | no | – | Shows details in `/api/health` |

The other limits (sign-ups, photos per hour, demo account) are in `backend/app/config.py`.

For the frontend, `VITE_BACKEND` (default `http://127.0.0.1:8004`) is the target of the dev-server proxy.

## Technical Deep Dive

**Why CLIP?** No labelled Indian food dataset that is large and clearly licensed was available, and training a CNN on a 2-core CPU isn't realistic. CLIP gives a strong image representation plus zero-shot naming, so adding a food is one line of text. ONNX keeps the models at 345 MB on disk (int8 vision, full-precision text) and inference at about 22 ms on a 2-thread CPU, with no PyTorch on Windows.

**Why this preprocessing?** It is exactly what CLIP was trained with (bicubic resize of the short side, centre crop, CLIP mean/std). Anything else shifts the embedding distribution. EXIF rotation matters because phone photos are often stored sideways. Batch size is 1 because dynamic quantisation computes activation ranges per batch, so a batch would change individual results.

**Baselines.** A majority-class baseline (2%) shows the task isn't trivial. The single-prompt zero-shot model is the phase-1 baseline. Zero-shot restricted to the 45 labelled classes separates "the probe is better" from "the probe has fewer classes to choose from" (86.3% vs 92.1% in the run of 2026-11-26, so that probe really was better).

**Features.** Frozen 512-d CLIP image embeddings, with no hand-crafted features. The probe is a logistic regression on them. It is linear, fast, and trains in seconds on 734 examples. C was chosen from {10 … 300} on val.

**Why the hybrid mixes only inside the probe's classes.** A plain average would push every class the probe never saw to near zero, so the app could never answer "idli" again. With the within-group mix, zero-shot still decides how likely the photo is to be one of the 68, and the probe decides which of them. With a fifth of the dishes hidden from training, top-1 on those dishes stays at the zero-shot level (56.0% against 56.4%).

**Inference.** Decode and validate → embed → zero-shot (a matrix multiply with a cached 189×512 matrix) → probe (a 68×512 matrix multiply) → temperature → optional kNN → decision. Only the vision tower runs per request. The text tower runs once per food-list change, and the result is cached by hash.

**Confidence.** Raw CLIP softmax was under-confident here (mean 0.35 while 79% correct; the 2026-11-26 comparison traced most of this to the INT8 text embeddings: with fp32 text, raw zero-shot is already calibrated, ECE 0.015). Temperature scaling is a one-parameter fix: it doesn't change the ranking and is fitted on val. The current model needs almost no correction (T = 1.04, ECE 0.029 on licensed test photos). The abstention threshold is the lowest one that reaches 85% accuracy on val and cross-validated train photos, and it held on test (86.2%).

**Failure modes.** Shawarma → burrito, flatbread mix-ups, colour-driven gravy confusions, mixed plates (one label for a thali), unusual lighting (a dark-photo warning exists but doesn't change the prediction), near-synonym labels in the food list (chicken curry vs butter chicken), and out-of-distribution photos. Personalised probabilities aren't calibrated; the API says so with `calibrated: false`.

**Metrics that matter for this product.** Top-5 accuracy, because the user can fix a wrong guess with one tap. Accuracy when answering, because a wrong preselected dish gets logged by people who don't look closely. Nutrition error, because a correct dish name with a 40% wrong calorie value is still a bad log; that is why the provenance badge exists.

**Data required next.** Real phone photos of home-cooked Indian meals with dish labels and, ideally, weighed portions. Also more non-food images for the guard. The class mapping and loaders make it straightforward to add a new labelled set.

**Scaling.** Inference is stateless apart from the per-user memory (at most 500 embeddings per request). Several uvicorn workers or replicas work as-is, except the login rate limiter, which is in-memory and would need Redis. For much larger per-user memories, a vector index (e.g. MongoDB Atlas Vector Search) would replace the brute-force kNN. Photos are small thumbnails in MongoDB; at scale they would move to object storage.

**What changes for production.** HTTPS; `ENV=production` with a real secret; image storage outside the database; a shared rate limiter; request logging with correlation ids; periodic re-calibration on real user photos (with consent); an opt-in to use corrections for training a better probe; a UI for editing portions based on actual weighed data.
