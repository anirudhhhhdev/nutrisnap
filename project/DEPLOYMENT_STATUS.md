# Deployment (31 December 2026)

| | Host | Address | State |
|---|---|---|---|
| Website | Vercel | https://nutrisnap-anirudh-ed2c.vercel.app | Commit `b84d79e`, deployed through the Vercel API from GitHub `main`, root directory `frontend`. Not automatic |
| API | Render, free | https://nutrisnap-api-o5pk.onrender.com/api/health | Commit `b84d79e`, `ok`. Deploys every push to `main` |
| Database | MongoDB Atlas M0 | | In use |

Variables, names only. Render: ENV, MONGO_URI, MONGO_DB, JWT_SECRET, CORS_ORIGINS, ONNX_THREADS, PROXY_SECRET (new), ADMIN_TOKEN (optional). Vercel: PROXY_SECRET (new).
