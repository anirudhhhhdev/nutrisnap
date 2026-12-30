# Training, measurements and errors

All numbers come from files in [`experiments/results/`](../experiments/results/). The short version is in the [README](../README.md);
an explanation in simple words is in [HOW_IT_WORKS.md](HOW_IT_WORKS.md).

## Current model: `2026-12-28_licensed`

Trained only on 734 openly licensed Wikimedia Commons photos (68 dishes), checked by eye before any model saw them. Everything is chosen
on val or cross-validated train photos; test photos are only scored.

| Same photos, before → after | Licensed test (516) | Research test (2,461) | Hand-picked Commons (79) |
|---|---|---|---|
| Top-1 | 57.8% → **61.2%** (difference +0.8 to +6.2, 95%) | 78.0% → **78.1%** | 86.1% → 86.1% |
| Top-5 | 85.7% → **87.4%** | 95.7% → **93.6%** (worse) | 98.7% → 98.7% |
| Answers without asking | 61.6% → **43.4%** (less often) | 76.6% → **62.4%** (less often) | |
| Right when it answers | 74.2% → **86.2%** | 87.3% → **93.0%** | |
| ECE | 0.048 → **0.029** | 0.052 → **0.070** (worse) | |

"Before" is `2026-11-26_main-int8rr`, trained on the research photos.

**Which training photos? (B8)** Licensed test top-1, and in brackets the same for dishes hidden from training:

| Option | Licensed test | Research test | Licence |
|---|---|---|---|
| Before: research photos | 57.8% | 78.0% | unclear |
| No training (zero-shot) | 57.2% (56.4%) | 77.4% | clear |
| **Probe on licensed photos** | **61.2%** (56.0%) | 78.1% | clear |
| Tip-Adapter on licensed photos | 59.3% (55.8%) | 78.1% | clear |
| Probe on both sets | 63.2% (55.6%) | 86.4% | unclear |

**Confused pairs (B11), research test:** kathi roll → shawarma 29% → 1.5% (top-1 50% → 63%). Naan → aloo paratha got worse, 1.4% → 5.6%
(top-1 73% → 73%). Dosa → aloo paratha was already 0% since November; dosa top-1 fell from 79% to 71%.

**Paneer bhurji (B4)** joined the food list; all other results stayed the same. Only two of its photos are in the test set, so its accuracy is not measured.

**Not food (B9):** 314 licensed non-food photos, 88 of them test. Caught: 72.7% → **93.2%** with the threshold 0.55 → 0.95; food wrongly refused 0% → 0.8%.

**Several dishes (B3):** 51 thali photos with 130 dishes, labelled by eye. The app's list contains 24.6% → **20.8%** of the dishes (worse). With one dish marked:
top-1 52.8% → 49.1%, top-5 85.2% → **81.5%** of 108 dishes (also worse, by four dishes).

**Personalisation (B10):** re-tuned for this model. Top-1 on the research test 78.1% → 81.3% with up to 3 corrections per dish and 84.4% with all;
0.5% and 0.6% of photos went from right to wrong.

**Browser resize (B6):** for 79 photos shrunk by the app's own code in Chromium, the top answer changed for 10% of them. Top-1 was 59.5% for the originals and 65.8% after
shrinking, so shrinking changes some answers but shows no loss. The files went from 265 to 97 KB (median).

**Nutrition (B5, B2)** (`backend/data/usda_verification.json`): 96 foods copy a USDA record and 93 are calculated from a recipe. The old hand-written
numbers differed by 10% (median) from the USDA records and by 12% from the recipes; the largest gaps were dal baati (380 → 212 kcal per 100 g, now with its dal), mutton curry (190 → 113) and poha (130 → 203).
78 of 260 serving weights come from USDA portion tables.

**Precision, recall and F1** ([files](../experiments/results/2026-12-30_class-report/)). Precision: of all photos called "idli", how many are idli.
Recall: of all idli photos, how many are called "idli". F1 combines both. "Macro" means every dish counts the same.

| Test set | Accuracy | Macro precision | Macro recall | Macro F1 |
|---|---|---|---|---|
| Licensed (516 photos, 68 dishes) | 61.2% | 0.750 | 0.612 | 0.646 |
| Research (2,461 photos, 45 dishes) | 78.1% | 0.894 | 0.783 | 0.829 |

Licensed set, dishes with at least 10 photos. Weakest: shawarma 0.17, dal 0.27, aloo paratha 0.46. Best: chole bhature 0.95, burger 0.95, hot dog 0.92.
Most dishes have fewer than 10 test photos, so single values are rough.

![Confusion matrix](../experiments/results/2026-12-30_class-report/licensed_test_confusion.png)

**Damaged photos** ([file](../experiments/results/2026-12-30_robustness/metrics.json)), the same 516 photos:

| Photo | Top-1 | Top-5 | Names a dish | Right when it does | Warns about the photo |
|---|---|---|---|---|---|
| Original | 61.2% | 87.4% | 43.2% | 86.1% | 0% |
| Light blur | 55.4% | 82.2% | 37.4% | 87.1% | 1% |
| Blur | 29.3% | 49.4% | 14.0% | 79.2% | 99% |
| Strong blur | 6.0% | 13.4% | 2.3% | 50.0% (12 photos) | 100% |
| Dark | 51.9% | 80.2% | 32.6% | 84.5% | 83% |
| Overexposed | 41.1% | 64.3% | 21.9% | 79.7% | 5% |
| Noise | 48.8% | 77.1% | 29.8% | 85.1% | 0% |
| Strong JPEG compression | 41.7% | 68.2% | 21.5% | 74.8% | 0% |
| 64 pixels | 38.6% | 64.3% | 20.5% | 84.0% | 58% |
| Turned by 90° | 55.2% | 82.0% | 36.8% | 83.2% | 0% |

The app gets careful when a photo is bad, which is what it should do. Weak point: it rarely warns about overexposed photos.

**Not food, same run.** False acceptance (a non-food photo gets a dish name): **0 of 88 photos** and 0 of 37 blank, noise, text and screenshot images.
Six of the 88 got "not sure" instead of "not food". False rejection (a food photo is called "not food"): 0.8%.

Files: `experiments/results/2026-12-28_*` and `2026-12-30_*`.

## Earlier model and history

Until December 2026 the app model came from run **`2026-11-26_main-int8rr`**. It uses the same data, splits and config as the original `2026-09-16_main`, with two model-file changes found in the [ONNX study](COMPARISON.md): label embeddings from the **full-precision text tower** ([report](../experiments/reports/2026-11-26_main.md)), and a **vision model quantised here** (int8, per-channel, reduce_range) that runs about 2× faster ([report](../experiments/reports/2026-11-26_vision-hotfix.md)). Everything was re-fitted on val. All numbers are stored in `experiments/results/`. No synthetic data was used.

> **Incident, 2026-11-26.** The first version of the faster vision model (`2026-11-26_main-int8vision`) gave wrong answers on Render's CPUs, because int8 arithmetic saturates on CPUs without VNNI. It was replaced the same day, and the app now refuses to start recognition if the model's output on a reference photo doesn't match ([hotfix report](../experiments/reports/2026-11-26_vision-hotfix.md)).

**Accuracy, test split** (Food-101 30 classes + Indian Food Images 15 classes, 2,461 photos)

| Model | Classes | Top-1 | Top-5 | Indian top-1 | Top-1 in the original model files (`2026-09-16_main`) |
|---|---|---|---|---|---|
| Majority class | – | 2.0% | 10.0% | 0.0% | 2.0% |
| Zero-shot, single prompt | 188 | 75.7% | 93.7% | 73.3% | 52.3% |
| Zero-shot, 7-prompt ensemble | 188 | 77.4% | 93.3% | 75.7% | 55.2% |
| Zero-shot ensemble, restricted to the 45 labelled classes | 45 | 86.3% | 97.8% | 85.3% | 68.1% |
| Linear probe on frozen CLIP embeddings | 45 | 92.1% | 99.2% | 93.4% | 92.5% |
| **Hybrid (app model)** | 188 | **78.0%** | **95.7%** | **76.4%** | 79.4% |

The hybrid's test top-1 is about where it was, but zero-shot alone is 22 points better, so the 143 foods without training photos are now recognised far more often (below). Most remaining top-1 misses are look-alikes (kathi roll → shawarma) or near-synonyms in the 188-food list (chicken curry → butter chicken, Greek salad → green salad), and the right dish is in the top 5 95.7% of the time.

**Calibration and abstention** (same run)

| | Value |
|---|---|
| Temperature (fitted on val) | 0.774 (originally 0.446) |
| ECE test, before → after | 0.158 → 0.052 (originally 0.443 → 0.062) |
| Abstention threshold (val target: 85% accuracy) | 0.52 |
| Test coverage / accuracy when answering | 76.7% / 87.3% |
| Declined test photos: correct dish in top-5 | 86.4% |

![Reliability and coverage](../experiments/results/2026-11-26_main-int8rr/calibration.png)

**Out-of-distribution: hand-picked Commons photos (79)**

| Model | Top-1 | Top-5 | Top-1, original model files |
|---|---|---|---|
| Single prompt | 78.5% | 98.7% | 36.7% |
| Ensemble | 84.8% | 98.7% | 50.6% |
| **Hybrid (app)** | **86.1%** | **98.7%** | 63.3% |
| Hybrid, the 23 photos of dishes the probe never saw | 82.6% | | 26.1% |

With only 79 photos, ±3 photos (±4 points) is noise.

**Not-food guard:** 88.9% of non-food test images flagged (16/18), no food images wrongly flagged (0/2,461), ROC-AUC 0.993, threshold 0.55 chosen on 18 val images. The non-food sample is small.

**Simulated personalisation:** top-1 goes from 78.0% to 80.3% with ≤ 3 corrected photos per class, and to 83.3% with all 439 ([run](../experiments/results/2026-12-26_personalize-gate/metrics.json)). Before 26 December 2026 it was 81.7% and 84.8%, but it changed 1.3% and 1.9% of the photos from right to wrong; now 0.2% and 0.3%.

**Latency** (2 CPU threads, shared machine with AVX-512 VNNI): the vision model takes **22 ms** per image, down from 47 ms with the original model (measured on 2026-11-26; whole-recognition timings of 22 / 118 ms were measured on the superseded first version, which has the same speed). Speed on Render's CPUs has not been measured. The full `/api/recognize` round trip, including upload parsing and MongoDB, was 70.6 ms / 352 ms with the original model (`2026-09-16_latency`); it has not been re-measured.

**Live, 2026-09-17, original model:** The CLIP ONNX model loads in the container (188 classes) and real inference runs on CPU in **≈4.5 s** per image. `tests/fixtures/pizza.jpg` returned **Margherita Pizza at 0.992**, with nutrition attributed to *USDA FoodData Central — FNDDS 2021-2023*. `tests/fixtures/dosa.jpg` was a **top-1 miss**: *Aloo Paratha* (0.315) ranked above the correct *Masala Dosa* (0.251), which is the kind of confusion the zero-shot model is expected to make between similar Indian dishes. A non-image upload was rejected with **415**.

**Nutrition data** (`backend/data/usda_verification.json`): 95 of 188 foods verified against USDA FoodData Central (29 of 113 Indian dishes). Compared with those 95 records, the original hand-written estimates had a median kcal error of **11%**, and some were far off: pakora 320 vs 125 kcal/100 g, chicken biryani 180 vs 104, falafel 333 vs 514.

**Not measured:** accuracy on real users' phone photos (*Dataset required before evaluation.*), and accuracy of the serving-size weights (*Not measured yet.*).

## Error Analysis

`experiments/results/2026-09-16_main/errors.json` (original model files; the current run's is `2026-11-26_main-int8rr/errors.json`) lists the top confusion pairs for the app model and for zero-shot, the 30 most confident mistakes (with dataset row ids), and per-class accuracy. What stands out:

1. **Wrapped foods collapse onto "shawarma".** 44% of kathi rolls and 44% of breakfast burritos are predicted as shawarma, and 8 of the 10 most confident mistakes (confidence ≥ 0.97) are shawarma. Shawarma is not one of the probe's classes, so zero-shot keeps sending probability there, and the probe cannot push it back.
2. **Flatbreads get confused with each other:** naan → aloo paratha (28%), and chole bhature → aloo paratha or aloo tikki.
3. **Colour drives zero-shot mistakes:** jalebi → *orange* (35% zero-shot, 19% hybrid), kofta → paneer butter masala (31% zero-shot), pav bhaji → dal makhani (28% → 11%).
4. **Some mistakes are label overlap, not model errors:** Caesar and Greek salad → "green salad" (28%, 18%).
5. **Zero-shot vs probe on Indian dishes:** zero-shot was almost useless on kofta (1.5%), pakora (1.3%) and chole bhature (0%). The probe lifts these to 69–80%. *Update 2026-11-26:* most of this gap comes from the INT8 text tower. With fp32 text embeddings, zero-shot Indian top-1 is 85.7% instead of 42.0% ([docs/COMPARISON.md](COMPARISON.md)).

Fixes that follow from this are listed under Future Work: add a probe class for shawarma and wraps, and add more flatbread training data.

## Model Comparison: CNN vs Transfer Learning vs CLIP

Added on 2026-11-26. Full write-up: **[docs/COMPARISON.md](COMPARISON.md)**. How CLIP works and why
zero-shot is possible: **[docs/CLIP.md](CLIP.md)**. Datasheet: **[docs/DATASET.md](DATASET.md)**.

Same 45 classes, same splits (test 2,461), same scoring rule:

| Approach | Labelled food photos | Test top-1 | Indian top-1 | Unseen Commons photos (56) | New dishes (23, 188-way) |
|---|---|---|---|---|---|
| CNN from scratch (2.4 M params) | 1,800 | 34.9% | 54.9% | 25.0% | 0% (can't) |
| ResNet-50 ImageNet, frozen + LR | 1,800 | 71.5% | 79.2% | 71.4% | 0% (can't) |
| ResNet-50 ImageNet, fine-tuned | 1,800 | 82.4% | 92.1% | 80.4% | 0% (can't) |
| CLIP zero-shot, INT8 text tower (shipped until 2026-11-26) | **0** | 67.9% | 42.0% | 80.4% | 21.7% |
| CLIP zero-shot, **fp32 text tower** | **0** | 86.4% | 85.7% | 92.9% | **82.6%** |
| CLIP + linear probe (app) | 1,800 | **92.3%** | **93.6%** | 89.3% | 0% (probe part) |
| CLIP + Tip-Adapter (training-free), fp32 text | 1,800 | 90.4% | 91.8% | **94.6%** | – |

![Few-shot curve](../experiments/results/2026-11-26_compare/few_shot.png)

Key findings:

1. **The INT8 text tower costs ~19 points of zero-shot accuracy.** Its embeddings have 0.74 cosine to
   fp32. Rebuilding the cached label matrix with the fp32 text tower lifts 188-way zero-shot test top-1
   from 55.1% to 77.2%, and new-dish top-1 from 21.7% to 82.6%, at no cost per request (the matrix is
   cached). This also corrects two earlier conclusions: the weak zero-shot results on Indian dishes,
   and "raw CLIP is under-confident", were mostly quantisation effects. **Applied** in run
   `2026-11-26_main` (see Results).
2. **Zero-shot CLIP with no food photos beats a fine-tuned ImageNet ResNet-50** trained on all 1,800
   (86.4% vs 82.4%), and is the only approach that can name dishes it has no photos of.
3. **Adaptation still helps:** the probe adds 6 points. Tip-Adapter adds 4 with nothing trained, and is
   the best choice with 1–8 photos per class (with 1 photo per class, a plain probe is *worse* than zero-shot).
4. **Uncertainty:** after temperature scaling, every model has ECE ≤ 0.048. Max-probability, entropy and
   margin rank right above wrong answers equally well (AURC within 0.01), which supports the app's
   threshold on calibrated top-1 probability.
5. **ONNX:** PyTorch → ONNX fp32 is lossless and 2× faster. Static INT8 gives another 3.3× (ResNet-50:
   70.7 → 10.9 ms, 94 → 24 MB, −1.6 points). A per-channel INT8 CLIP vision model quantised here is
   **2.2× faster** than Xenova's downloaded one (19.9 vs 43.8 ms) and closer to fp32 (cosine 0.973 vs 0.932).
   **Applied**, after a production incident: that version saturates on CPUs without VNNI (Render), so the
   app now uses the same quantisation with `reduce_range`, which is just as fast and safe everywhere,
   with accuracy equal to the old model ([hotfix report](../experiments/reports/2026-11-26_vision-hotfix.md)).
   fp16 saves disk but not time on CPU. The vision encoder is 90% of a request's 50 ms.
6. **Data leak found:** 49 test photos are byte-identical to train/val photos in the Indian source
   dataset (kofta 24, vada pav 17, …). Removing them changes every model by under 0.5 points.

## Training

The only model trained in this project is the **linear probe**: a multinomial logistic regression on frozen CLIP embeddings. CLIP itself is used as downloaded.

```powershell
cd backend
pip install -r requirements-ml.txt
python -m ml.datasets        # samples Food-101 (30 classes) + Indian Food Images (15 classes); ~1 GB download
python ..\experiments\run.py --config ..\experiments\configs\main.yaml
```

`run.py` embeds all images (about 10 minutes on 2 CPU cores; cached afterwards), picks the probe's C and the hybrid weight on val, fits the temperature, abstention and not-food thresholds on val, scores test, and writes `backend/artifacts/recognizer.json` and `probe_v1.npz/.json`. The sidecar JSON records the run id, date, dataset manifest hashes, sizes, C, seed, library versions and metrics.

## Evaluation

Metrics, and why each one:

- **Top-1 / top-5 accuracy.** The UI shows five choices, so top-5 is what decides whether the user can fix a mistake with one tap.
- **Macro top-1.** Class sizes differ (the Indian classes have 34–134 test images).
- **ECE, Brier, NLL and a reliability table.** The API exposes a probability, so it should mean what it says.
- **Coverage vs accuracy.** This is the trade-off that sets the "not sure" threshold.
- **Not-food guard:** flag rates at the chosen threshold, plus ROC-AUC.

Splits: train 1,800 / val 900 / test 2,461 real photos. Food-101 test photos come from its official held-out split. Everything is tuned on val. A separate set of 79 hand-picked Wikimedia Commons photos is kept as an out-of-distribution check; 23 of them belong to classes the probe never saw. Details: [data/README.md](../data/README.md).

## Experiments

See [experiments/README.md](../experiments/README.md) for the run table and how to add a run. The current app model is described in [experiments/reports/2026-11-26_vision-hotfix.md](../experiments/reports/2026-11-26_vision-hotfix.md), the faster vision model in [experiments/reports/2026-11-26_main-int8vision.md](../experiments/reports/2026-11-26_main-int8vision.md), the fp32 text-tower switch in [experiments/reports/2026-11-26_main.md](../experiments/reports/2026-11-26_main.md), and the original run in [experiments/reports/2026-09-16_main.md](../experiments/reports/2026-09-16_main.md).
