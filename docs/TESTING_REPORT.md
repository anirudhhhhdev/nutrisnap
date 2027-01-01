# Testing report (30 December 2026)

| Suite | Result | What it covers |
|---|---|---|
| Backend (pytest, real MongoDB) | 131 passed | Login, limits, foods, nutrition maths, meals, recognition, personalisation, privacy |
| Frontend (vitest) | 44 passed | Portions, unknown values, results, forms |
| Browser (Playwright, real model) | passed | The whole journey: sign up, photo, correction, diary, trends, delete, guest; phone, tablet and desktop widths; accessibility scan |
| Code checks (ruff, oxlint, TypeScript) | no findings | |

Run them with the commands in the [README](../README.md#tests).

## Requested test cases

| Area | Case | How it is tested | Result |
|---|---|---|---|
| Recognition | Indian and international dishes, similar dishes, unseen photos | 516 + 2,461 test photos | [MODEL_EVALUATION.md](MODEL_EVALUATION.md) |
| | Not food: people, animals, vehicles, buildings, documents, objects | 88 photos | 93% "not food", 7% "not sure", none named as a food |
| | Blank images, noise, pages of text, app screenshots | 37 images made for the test | 36 "not food", 1 "not sure" |
| | Blurry, dark, noisy, tiny, turned photos | the 516 photos, damaged | Less often right, but the app says "not sure" more often |
| | Wrong file type, broken, empty, too large | backend tests | Refused with a clear message |
| Nutrition | Per 100 g to portion, sizes, grams | backend and frontend tests | Passed |
| | Missing values | backend and frontend tests | Shown as "–", never as 0 |
| | Mixed dishes | recipe calculation test | Passed; recipes are assumptions |
| | Impossible amounts (0, over 3 kg, over 100 servings) | backend tests | Refused |
| Personalisation | Right, wrong and repeated corrections | backend tests; simulation on 2,461 photos | 78.1% → 84.4%; 0.6% of photos went from right to wrong |
| Website | Upload, results, history, errors, phone and tablet | browser test | Passed |
| | Camera | – | **Not tested automatically**; try it once on a real phone |

## Speed and memory

Build machine, 2 CPU threads ([file](../experiments/results/2026-12-30_performance/metrics.json)):

| | |
|---|---|
| Loading the model | 0.5 s (labels already prepared) |
| One photo | 34 ms |
| One photo, also looking for other dishes | 172 ms |
| Peak memory of the recognition part | 240 MB (Render's free limit is 512 MB for the whole API) |

## Live site (30 December 2026, after the release)

| Check | Result |
|---|---|
| Health, demo login | `ok`; login 2.0 s |
| Photo (pizza), also looking for other dishes | right, 99%; 3.5 to 3.9 s (6 requests) |
| Photo without that search | right, 99%; 1.1 to 1.2 s (6 requests) |
| First visit after about 15 quiet minutes (two measurements) | 28 s and 38 s until the API answers, because Render's free server sleeps; then 0.7 s |
| Save, edit and delete a meal | worked; the meal was gone afterwards |
| Diary without a login | refused (401) |
| All pages in a browser, desktop; diary on a phone width | no errors, nothing cut off |
| GitHub's browser test on `main` | passed |

After the library updates (31 December 2026) the same checks passed again: login 2.2 s, pizza right with 99% in 3.8 s (2 requests), meal saved,
edited and deleted, all pages without errors. The same checks passed after the update of 1 January 2027.

## Not tested

- Photos of many different dishes on the live site; one pizza photo was used there.
- Photos from real users, and calories against weighed meals.
