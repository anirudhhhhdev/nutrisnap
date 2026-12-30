# Model card: NutriSnap food recognizer (`2026-12-28_licensed`)

The same information is served at `GET /api/model` and shown on the app's **Model** page.

## What it is

| | |
|---|---|
| Task | Name the dish in a photo, from a fixed list of 189 foods (114 Indian) |
| Backbone | **CLIP ViT-B/32** (Radford et al., OpenAI, 2021). Pretrained and **not trained by this project** |
| Weights | [Xenova/clip-vit-base-patch32](https://huggingface.co/Xenova/clip-vit-base-patch32) ONNX export: `vision_model_int8.onnx` (89 MB, runs per request: the fp32 export quantised by `scripts.download_models` with onnxruntime dynamic quantisation, **int8 weights, per-channel, reduce_range**, SHA-256 prefix `167c5642b6126bb8`; checked at startup against a reference embedding) and `text_model.onnx` (254 MB, **full precision**, runs only to build the cached label embeddings); MIT licence |
| Runtime | onnxruntime (CPU); no PyTorch |
| Trained by this project | A **multinomial logistic regression** (linear probe) on frozen 512-d image embeddings. 68 dishes, 734 openly licensed Wikimedia Commons photos checked by eye (credits: `backend/ml/licensed/manifest.json`), classes weighted equally, C = 100 chosen on val, seed 42. Artifact: `backend/artifacts/probe_v1.npz` (131 KB) + `probe_v1.json` |
| Fitted on validation data | Temperature T = 1.04 and abstention threshold 0.64 (980 val and cross-validated train photos), not-food threshold 0.95 (214 non-food photos), probe weight 1 (`backend/artifacts/recognizer.json`, which also records the text tower and the vision model's hash; the app logs a warning if different files are loaded) |

## Inference

1. **Validate:** magic bytes must be JPEG, PNG or WebP; at most 8 MB; at most 40 MP (checked from the header before decoding); at least 32 px per side.
2. **Preprocess** (`clip-224-bicubic-centercrop-v1`): apply EXIF rotation → RGB → resize the shortest side to 224 (bicubic) → centre crop 224×224 → scale to [0, 1] → normalise with mean (0.4815, 0.4578, 0.4082) and std (0.2686, 0.2613, 0.2758) → NCHW float32, batch size 1. Batching changes results with dynamic quantisation, because activation ranges are computed per batch.
3. **Embed:** the vision model outputs `image_embeds` (512), which is L2-normalised.
4. **Zero-shot:** each food has 7 prompt templates (plain and descriptive names). Each prompt goes through the text model separately, with no padding, because this export pools at EOS and takes no attention mask. The prompt embeddings are averaged and re-normalised, giving a 189×512 label matrix that is cached as `.npy`. Scores are `softmax(100 · cos)`.
5. **Probe (hybrid):** zero-shot decides the total probability M of the 68 probe classes. Inside that group the two are multiplied (`zero-shot × probe`, then scaled back to M). The other classes keep their zero-shot probability.
6. **Calibrate:** `softmax(log p / T)` with T = 1.04.
7. **Personalise (optional, per user):** a kNN over the user's corrected photos (cosine ≥ 0.72, k = 5) is blended in with weight α ≤ 0.5, and only if the model is below 70% sure or the photo is nearly the same as a corrected one (cosine ≥ 0.90). Probabilities after this step are **not** calibrated, and the API reports `calibrated: false`.
8. **Decide:** food score < 0.95 → `not_food`; top-1 < 0.64 → `uncertain` (no preselection in the UI); otherwise `confident`.
9. **Extras:** a multi-item hint from 5 crops (2×2 grid + centre), and rule-based quality warnings (dark, overexposed, blurry).

## Evaluation

| | Licensed Commons photos (516, 68 dish labels) | Research photos (2,461, 45 dishes) |
|---|---|---|
| Top-1 / top-5 (189 foods) | 61.2% / 87.4% | 78.1% / 93.6% |
| Zero-shot only | 57.2% / 86.2% | 77.4% / 93.3% |
| Dishes hidden from training, top-1 (zero-shot) | 56.0% (56.4%) | 76.1% (77.0%) |
| ECE | 0.029 | 0.070 |
| Coverage / accuracy at threshold 0.64 | 43.4% / 86.2% | 62.4% / 93.0% |

- **Hand-picked Commons photos (79):** 86.1% / 98.7%. ±4 points is noise.
- **Not food:** 93.2% of 88 non-food test photos caught; 0.8% of 516 food photos wrongly refused.
- **Thali photos (51, 130 dishes):** the suggestions contain 20.8% of the dishes. With one dish marked: top-1 49.1%, top-5 81.5% (108 dishes).
- **Per dish:** macro precision 0.75, recall 0.61, F1 0.65 (licensed); 0.89, 0.78, 0.83 (research).
- **Blurred photos** (1.5% of the short side): top-1 29.3%, but the app names a dish for only 14% of them.
- **Browser resize:** on 79 photos the top answer changed for 10%; top-1 was 59.5% for the originals and 65.8% after shrinking.
- **Latency, vision model:** about 20 ms per image on the build machine. Not measured on Render's CPUs. Peak RSS 243 MB (measured in November).

Files: `experiments/results/2026-12-28_*` and `2026-12-30_*`.

## Intended use and limits

- Intended for logging personal meals, with a human confirming every entry. It is not for medical or dietary decisions.
- The list is closed: anything not among the 189 foods is forced onto the nearest one.
- It classifies the whole photo. A thali or mixed plate gets one label, plus a crop hint.
- Portion size is not estimated. Nutrition values are copied from USDA records for 96 foods and **calculated from a typical recipe** for 93.
- It was trained and evaluated on web and restaurant photos. It has not been evaluated on real users' phone photos (**Dataset required before evaluation**).
- Known confusions: shawarma → burrito, paneer curries → sarson saag, butter chicken → chicken curry, dal → rasam, nachos → potato chips.
- Privacy: stored per user are a 480 px thumbnail (EXIF dropped; deleted after 24 h if not logged) and the 512-d embedding. Embeddings of corrected photos are kept for personalisation until the user deletes them (`DELETE /api/corrections`).

## Change log

- **2026-12-28 (`2026-12-28_licensed`):** the probe is now trained only on openly licensed photos; the research sets of
  unclear licence are used only for testing. Paneer bhurji was added (no other result changed). On unseen licensed photos top-1 went from
  57.8% to 61.2% (95% interval of the difference: +0.8 to +6.2 points) and stayed level on the old test set (78.0% → 78.1%), but top-5 there fell
  from 95.7% to 93.6%. The app answers less often and is right more often when it does. Dishes found on thali photos fell from 24.6% to 20.8%.
- **2026-11-26 (`2026-11-26_main-int8rr`, hotfix):** the `main-int8vision` model gave wrong answers on
  Render (int8 saturation on CPUs without VNNI). It was re-quantised with `reduce_range` (same speed, safe on
  all x86 CPUs, verified under an emulated Haswell CPU), and a startup self-check was added that refuses to
  load a vision model whose output on a reference photo differs from the fitted one
  ([report](../experiments/reports/2026-11-26_vision-hotfix.md)).
- **2026-11-26 (`2026-11-26_main-int8vision`):** the vision model is now quantised locally (per-channel int8)
  instead of Xenova's 8-bit export: 2.1× faster, and closer to fp32 (test zero-shot loss to quantisation
  0.8 vs 2.2 points). Re-fitted on val. Test top-1 changed from 77.3% to 79.1%, and Commons from 86.1% to 79.7%
  (within noise: the fp32 vision model scores 82.3% there).
- **2026-11-26 (`2026-11-26_main`):** the label embeddings are now built with the full-precision text
  tower. The 8-bit one used before had only 0.74 cosine similarity to fp32
  ([COMPARISON.md](COMPARISON.md)). All val-fitted settings were re-fitted. Test top-1 changed from 79.4% to
  77.3%, Commons top-1 from 63.3% to 86.1%, and ECE after scaling from 0.062 to 0.046. The same work
  found 49 test photos that duplicate train/val photos in the Indian source data; removing them
  changes accuracy by under 0.5 points ([DATASET.md](DATASET.md)).
- **2026-09-16 (`2026-09-16_main`):** first calibrated hybrid model.
