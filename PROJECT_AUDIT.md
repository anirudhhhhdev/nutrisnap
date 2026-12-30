# Project audit (30 December 2026)

What the code really does, checked by reading and running it. It describes the branch `cleanup-2026-12`, not the older live version.
The audit from September, before any clean-up, is in [docs/AUDIT.md](docs/AUDIT.md).

| Component | Existing status | Problems | Required work |
|---|---|---|---|
| Frontend | COMPLETED | – | – |
| Backend | COMPLETED | – | – |
| Food recognition | COMPLETED | First suggestion right on 61% of everyday photos; similar dishes get mixed up | More photos of the weak dishes, best from real users |
| CLIP | COMPLETED | – | – |
| CNN | EXPERIMENTAL | Compared, but not in the app: less accurate than CLIP | None |
| Zero-shot classification | COMPLETED | – | – |
| Not-food check | COMPLETED | 7% of non-food photos get "not sure" instead of "not food"; none was named as a food | – |
| Several dishes on one plate | PARTIALLY COMPLETED | Finds only 21% of the dishes by itself; marking one dish works | A detection model, which needs labelled plates |
| Nutrition estimation | COMPLETED | 93 foods come from a typical recipe; accuracy against real meals is not measured | Weigh real meals |
| Portion estimation | COMPLETED (by choice) | A photo can't show the weight, so the user picks the portion | – |
| Personalisation | COMPLETED | Tested by simulation, not with real users | – |
| Database | BROKEN on the live site | MongoDB Atlas rejects the login | The owner updates `MONGO_URI` on Render |
| Security and privacy | COMPLETED | Password reset by email is missing | An email provider, if wanted |
| Testing | COMPLETED | New version not tested on the live site | After the release |
| Deployment | BROKEN | Live API is down; the website never deployed from GitHub | [project/NEXT_ACTIONS.md](project/NEXT_ACTIONS.md) |

## Which models are trained here?

| Model | What it is | In the app? |
|---|---|---|
| CLIP ViT-B/32 | **Pretrained** by OpenAI. Downloaded, made smaller (int8), never trained or fine-tuned here | Yes |
| Logistic regression on CLIP's numbers | **Trained here** on 734 openly licensed photos of 68 dishes | Yes |
| KNN personalisation | No training. Compares a photo with the ones the same user corrected | Yes |
| Tip-Adapter | No training needed. Compared; the logistic regression was better | No, experiment |
| Small CNN | **Trained here from zero** on 1,800 photos: 34.9% | No, experiment |
| ResNet-50 | Pretrained on ImageNet, **fine-tuned here** on 1,800 photos: 82.4%, against 92.3% for CLIP with a classifier on the same 45 dishes | No, experiment |

MobileNetV3 and EfficientNet were not tried. ResNet-50 already stands for that family, and only CLIP can name a dish it has no photos of.

## Found and fixed in this audit

| Problem | Fix |
|---|---|
| Sugar and saturated fat were missing | Added for every food, in the result, diary, own foods and API |
| Two dishes showed 0 g fibre because a value was missing | They now say "not known", and a day's total says how many meals it leaves out |
| USDA's paneer record lists 22.5 g carbohydrate per 100 g, which fresh cheese can't have. Ten foods used it | Paneer now uses the values of queso fresco (3.0 g), is marked approximate and explains why |
| No precision, recall or F1 per dish | [experiments/class_report.py](experiments/class_report.py) |
| Blurry, dark or blank images were never measured | [experiments/robustness.py](experiments/robustness.py) |
| No automatic check on tablet screens | Added to the browser test |

Not added on purpose: a cache for predictions. People rarely send the same photo twice, and CLIP needs only about 34 ms per photo on the build machine.

## Roadmap

1. Repair the database login (owner). 2. Approve and release this version. 3. Test the live site and measure its speed.
4. Later: weigh real meals, collect photos from users who agree, improve the weakest dishes (shawarma, dal, aloo paratha).
