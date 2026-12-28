# NutriSnap

[![CI](https://github.com/anirudhhhhdev/nutrisnap/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/anirudhhhhdev/nutrisnap/actions/workflows/ci.yml)

**A food diary for Indian and international meals.** Take a photo, confirm the dish, choose the portion, and the calories
and macros are saved.

**[Open the live app](https://nutrisnap-anirudh-ed2c.vercel.app)** and press **Try the demo**; no sign-up is needed.
The free server sleeps when nobody uses it, so the first request can take a minute or more.

<img src="frontend/public/demo.gif" width="270" alt="A photo of poha is recognised, a portion is chosen and the meal appears in the diary">

<sub>Poha photo: [Subhrajyoti07](https://commons.wikimedia.org/wiki/File:Home_made_poha_served_on_a_steel_bowl_with_a_spoon_placed_on_a_table.jpg), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).</sub>

## What it does

- **Suggests five dishes** out of 189 (114 Indian) and says how sure it is.
- **Asks instead of guessing** when it isn't sure, or when the photo shows no food.
- **Shows where a value comes from:** 97 foods copy a USDA record; 92 are calculated from a typical recipe with USDA values per ingredient, and the app shows the recipe.
- **Learns from your corrections,** only for you, and you can delete what it learned.
- **Diary, daily targets and trends,** with no calorie targets under 18 and no weight-loss goal when underweight.

## Key results

The model always chooses among all 189 foods. It is tested on two sets of photos it never trained on: 516 everyday
photos from Wikimedia Commons (hard) and 2,461 photos from two public research sets (cleaner).

| | Commons photos | Research photos | Before (research-photo model, same photos) |
|---|---|---|---|
| Right dish among the five suggestions | **87.4%** | **93.6%** | 85.7% · 95.7% |
| First suggestion is right | **61.2%** | **78.1%** | 57.8% · 78.0% |
| Right when it answers without asking | **86.2%** | **93.0%** | 74.2% · 87.3% |
| How often it answers without asking | 43% | 62% | 62% · 77% |

- **Not food:** 93% of 88 non-food photos are caught (73% before); 0.8% of food photos are refused by mistake.
- **Several dishes on a plate:** mark one dish and it is among the five suggestions for 81% of 108 dishes on thali photos.
  Without marking, the app finds only 21% of the dishes.
- **Portion size** is chosen by you, not estimated. **The accuracy of the calories is not measured.**

Sources: [app model](experiments/results/2026-12-28_licensed/metrics.json),
[comparison with the model before](experiments/results/2026-12-28_licensing-options/metrics.json),
[old and new cut-off](experiments/results/2026-12-28_before-after/metrics.json),
[thali photos](experiments/results/2026-12-28_multi-dish/metrics.json).

## Main limitations

- A photo can't show the amount, so the calories depend on the portion you choose.
- 92 foods use a typical recipe, so your kitchen may differ. 182 of 260 serving weights (such as 150 g for a katori) are estimates.
- About half of the foods have no accuracy test, and the test photos come from the web, not from users.
- Similar dishes get mixed up, for example shawarma with burrito and dal with rasam.

## Built with

React 19, TypeScript and Vite on Vercel · FastAPI in Docker on Render · MongoDB Atlas · CLIP ViT-B/32 (by OpenAI, not
trained here) with ONNX Runtime · a scikit-learn classifier trained here on 734 openly licensed photos ([credits](backend/ml/licensed/manifest.json))

## Run it on your computer

You need Python 3.11, Node 22 and MongoDB on `localhost:27017`. In Windows PowerShell:

```powershell
git clone https://github.com/anirudhhhhdev/nutrisnap.git
cd nutrisnap\backend
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python -m scripts.download_models      # once: about 600 MB, 345 MB are kept
python -m scripts.seed                 # foods and the demo account
uvicorn app.main:app --reload --port 8004
```

In a second window:

```powershell
cd nutrisnap\frontend
npm ci
npm run dev                            # open http://localhost:5176
```

On macOS or Linux use `python3.11 -m venv .venv`, `source .venv/bin/activate` and `cp`.

## Read more

| | |
|---|---|
| [How it works](docs/HOW_IT_WORKS.md) | Every step in simple words, with interview questions |
| [Results](docs/RESULTS.md) | All measurements, errors, training and the comparison with a CNN and ResNet-50 |
| [Architecture](docs/ARCHITECTURE.md) | Diagram, project structure, settings, design decisions |
| [API](docs/API.md) | Endpoints and error format |
| [Deployment](docs/DEPLOYMENT.md) | Vercel, Render and Atlas step by step |
| [Data](docs/DATASET.md) and [model card](docs/MODEL_CARD.md) | Where photos and values come from, intended use |

## Screenshots

| Sure | Not sure: you choose | Diary (sample data) |
|---|---|---|
| ![A confident result](docs/screenshots/snap-desktop.png) | ![An uncertain result](docs/screenshots/snap-uncertain-desktop.png) | ![Diary](docs/screenshots/diary-desktop.png) |

## Tests

```powershell
cd backend; pip install -r requirements-dev.txt; python -m pytest -q     # needs MongoDB
cd ..\frontend; npm run lint; npm test; npm run build
```

`e2e/run_e2e.sh` (Git Bash on Windows) plays through the whole app in a real browser and checks accessibility on every page.
GitHub runs the tests, the Docker build and a dependency check on every pull request, and the browser test on `main`.

## Good to know

- Photos are deleted after 24 hours. The demo account and visitors without an account get no stored photos.
- Password reset by email doesn't exist, because no email provider is connected.

## License

MIT, see [LICENSE](LICENSE). CLIP's weights are MIT-licensed by OpenAI. The photo collections used for training keep their own
terms ([data/README.md](data/README.md)) and are not part of this repository. The test photos are CC BY-SA 4.0
([credits](backend/tests/fixtures/ATTRIBUTION.txt)).
