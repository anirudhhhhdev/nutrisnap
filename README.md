# NutriSnap

[![CI](https://github.com/anirudhhhhdev/nutrisnap/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/anirudhhhhdev/nutrisnap/actions/workflows/ci.yml)

**A food diary for Indian and international meals.** Take a photo, confirm the dish, choose the portion, and the calories
and macros are saved.

**[Open the live app](https://nutrisnap-anirudh-ed2c.vercel.app)** and press **Try the demo**; no sign-up is needed.
The free server sleeps when nobody uses it, so the first request can take a minute or more.

<img src="frontend/public/demo.gif" width="270" alt="A photo of poha is recognised, a portion is chosen and the meal appears in the diary">

<sub>Poha photo: [Subhrajyoti07](https://commons.wikimedia.org/wiki/File:Home_made_poha_served_on_a_steel_bowl_with_a_spoon_placed_on_a_table.jpg), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).</sub>

## What it does

- **Suggests five dishes** out of 188 (113 Indian) and says how sure it is.
- **Asks instead of guessing** when it isn't sure, or when the photo shows no food.
- **Shows where a value comes from:** 95 foods are matched to USDA records, 93 are marked as estimates.
- **Learns from your corrections,** only for you, and you can delete what it learned.
- **Diary, daily targets and trends,** with no calorie targets under 18 and no weight-loss goal when underweight.

## Key results

2,461 test photos of 45 foods; the model chooses among all 188.

| | Result | Source |
|---|---|---|
| Right dish among the five suggestions | **95.7%** | [main run](experiments/results/2026-11-26_main-int8rr/metrics.json) |
| First suggestion is right | **78.0%** (Indian dishes 76.4%) | [main run](experiments/results/2026-11-26_main-int8rr/metrics.json) |
| When it answers without asking (77% of photos) | **87.3%** right | [main run](experiments/results/2026-11-26_main-int8rr/metrics.json) |
| Gap between confidence and reality (ECE) | 0.158 → **0.052** after calibration | [main run](experiments/results/2026-11-26_main-int8rr/metrics.json) |
| Portion size | **Chosen by you, not estimated** | |
| Accuracy of the calories | **Not measured** | |

## Main limitations

- A photo can't show the amount, so the calories depend on the portion you choose.
- 93 foods and all serving weights (such as 40 g for a roti) are estimates.
- Only 45 of the 188 foods have a proper accuracy test, with photos from the web and not from users.
- Similar dishes get mixed up, for example wraps with shawarma and naan with aloo paratha.

## Built with

React 19, TypeScript and Vite on Vercel · FastAPI in Docker on Render · MongoDB Atlas · CLIP ViT-B/32 (by OpenAI, not
trained here) with ONNX Runtime · a scikit-learn classifier trained here on 1,800 photos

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
