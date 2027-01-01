# Deployment (1 January 2027)

| | Host | Address | State |
|---|---|---|---|
| Website | Vercel | https://nutrisnap-anirudh-ed2c.vercel.app | Commit `8165439`, deployed through the Vercel API from GitHub `main`, root directory `frontend`. Not automatic |
| API | Render, free | https://nutrisnap-api-o5pk.onrender.com/api/health | Commit `8165439`, `ok`. Deploys every push to `main` |
| Database | MongoDB Atlas M0 | | In use. The API signs in as `nutrisnap-api`, which can only read and write the `nutrisnap` database |

Variables, names only. Render: ENV, MONGO_URI, MONGO_DB, JWT_SECRET, CORS_ORIGINS, ONNX_THREADS, PROXY_SECRET (new), ADMIN_TOKEN (optional). Vercel: PROXY_SECRET (new).
