# Technical documentation

The map for someone who wants to change the code. Simple explanations are in [HOW_IT_WORKS.md](HOW_IT_WORKS.md), the diagram and the reasons in
[PROJECT_ARCHITECTURE.md](PROJECT_ARCHITECTURE.md), endpoints in [API.md](API.md), hosting in [DEPLOYMENT.md](DEPLOYMENT.md).

## From photo to diary

| Step | Code |
|---|---|
| 1. Browser shrinks the photo to 512 px | `frontend/src/lib/image.ts` |
| 2. Size, file type and pixel count are checked, then it is decoded | `backend/app/recognize.py`, `backend/app/ml/preprocess.py` |
| 3. CLIP turns it into 512 numbers | `backend/app/ml/clip_model.py` |
| 4. Compared with 7 sentences for each of 189 foods (zero-shot) | `clip_model.py` |
| 5. The trained classifier reorders its 68 dishes | `backend/app/ml/probe.py`, `pipeline.hybrid_log` |
| 6. Confidence is corrected (temperature) | `backend/app/ml/calibration.py` |
| 7. The user's earlier corrections may help (KNN) | `backend/app/ml/personalize.py` |
| 8. Decision: confident, not sure, or not food | `backend/app/ml/pipeline.py` |
| 9. Portion → nutrients | `backend/app/services/nutrition.py`, `frontend/src/lib/nutrition.ts` |
| 10. Saved; a different choice is stored as a correction next to the original prediction | `backend/app/meals.py` |

## Nutrition

`nutrient = value per 100 g × grams ÷ 100`, for calories, protein, carbohydrate, fat, fibre, sugar and saturated fat.

- `null` means "not known". It is never turned into 0. `GET /api/meals` returns `not_known`, the number of meals each total leaves out.
- `backend/data/foods.json` is **generated**. Change `usda_mapping.json` or `recipes.json`, then run `python -m scripts.usda_verify`.
- Sugar means total sugars, so milk and fruit count too. That is why the app shows no sugar limit.

## Database (MongoDB)

| Collection | Content | Deleted |
|---|---|---|
| `users` | Email, password hash, profile | With the account |
| `foods` | Copy of `foods.json` for searching | Rebuilt at every start |
| `custom_foods` | Foods a user typed in | By the user or with the account |
| `meals` | Food, portion, nutrients at that moment, first prediction | By the user or with the account |
| `photos` | Small copy without location data | After 24 hours |
| `corrections` | CLIP numbers and the right dish, no picture | By the user or with the account |

## Common changes

| I want to … | Do this |
|---|---|
| Add a food | Add it to `foods.json` (name, `clip_name`, servings), give it a source as above, run the tests and `experiments/run.py` again |
| Train the classifier again | `python -m ml.licensed.collect fetch`, then `python ../experiments/run.py --config ../experiments/configs/licensed.yaml` in `backend/` |
| Change a limit | `backend/app/config.py` |

Personal corrections never train the shared model.
