# API

Interactive docs: `http://127.0.0.1:8004/docs` when running locally. In production the browser calls `/api/...` on
the Vercel address and Vercel forwards the request to Render.

**Sign-in:** send `Authorization: Bearer <token>`. Tokens last 7 days. "Public" below means no token is needed.

## Errors

Every error, including unknown URLs, has the same JSON shape:

```json
{"detail": "An account with this email already exists", "code": "conflict"}
```

`detail` is a sentence that can be shown to a person. Only for `validation_error` is it a list:
`[{"loc": ["body", "quantity"], "msg": "Input should be greater than 0"}]`. Program against `code`, not the text.

| Status | `code` | When |
|---|---|---|
| 400 | `bad_request` | The request makes no sense, e.g. a broken image or a wrong current password |
| 401 | `unauthorized` | No token, an expired or revoked one, or wrong sign-in details |
| 403 | `forbidden` | Not allowed for this account (the shared demo account can't change its settings) |
| 404 | `not_found` | Unknown URL, or an item that doesn't exist or isn't yours |
| 405 | `method_not_allowed` | Right URL, wrong method |
| 409 | `conflict` | Email already registered |
| 413 | `payload_too_large` | Photo over 8 MB |
| 415 | `unsupported_media_type` | Not a JPEG, PNG or WebP |
| 422 | `validation_error` | A field is missing or out of range |
| 429 | `rate_limited` | Too many requests; the `Retry-After` header says how many seconds to wait |
| 500 | `server_error` | A bug on our side |
| 503 | `unavailable` | The database or the recognition model isn't available |

## Account

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/auth/register`, `/api/auth/login` | Public. Returns a token |
| GET | `/api/auth/me` | Who am I |
| POST | `/api/auth/change-password` | Signs out every other device and returns a new token |
| POST | `/api/auth/logout-all` | Ends every session |
| GET | `/api/auth/export?format=json\|csv` | Download your data |
| DELETE | `/api/auth/me` | Delete the account and everything stored about it (password and `"confirm": "DELETE"`) |
| GET / PUT | `/api/profile` | Body details, goal, daily targets |
| POST | `/api/profile/estimate` | Preview targets without saving |

## Recognition

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/recognize?multi=&hour=` | Form field `image`. Limits: 30 an hour per user, 60 per network address |
| POST | `/api/recognize/guest` | Public "try it" on the landing page. Nothing is stored. 5 an hour per address |
| GET | `/api/recognize/status`, `/api/model` | Public. Is the model loaded; the model card |
| GET | `/api/photos/{id}` | Your own thumbnail, until it expires |
| GET / DELETE | `/api/corrections` | What personalisation has learned from you; forget it |

`/api/recognize` returns `candidates` (five foods with `probability`), `decision` (`confident`, `uncertain` or
`not_food`), `confidence`, `abstain_below`, `food_score`, `also_detected` (other dishes, each with the `box` where it was
seen), `quality_warnings`, `personalized` and `photo_id`.

## Food and diary

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/foods?q=&limit=&skip=` | Public. Search |
| GET | `/api/foods/{id}`, `/api/foods/meta` | Public. One food; how many are verified |
| GET / POST | `/api/custom-foods` | Your own foods |
| DELETE | `/api/custom-foods/{id}` | Remove one (meals already logged keep their numbers) |
| POST | `/api/meals` | Log a food. The server works out the nutrients |
| GET | `/api/meals?date=` | One day, grouped by meal. `not_known` counts the meals without a value for a nutrient |
| GET | `/api/meals/history?limit=&before=` | Older meals, page by page |
| GET | `/api/meals/usual?food_id=` | The portion you usually log for this food |
| PATCH / DELETE | `/api/meals/{id}` | Edit or delete |
| GET | `/api/trends?days=&end=` | Totals, averages, streak, top foods |

## Health

`GET /api/health` is public and says `ok` or `degraded`. In production, details (including which network address
the server sees for you) need the `X-Admin-Token` header.
