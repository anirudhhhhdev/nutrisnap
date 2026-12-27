# Deployment (checked read-only on 27 December 2026)

| | Host | Address | State |
|---|---|---|---|
| Website | Vercel | https://nutrisnap-anirudh-ed2c.vercel.app | Old version; one deployment ever (16 September, from the command line), not connected to GitHub |
| API | Render, free | https://nutrisnap-api-o5pk.onrender.com/api/health | **Down**: the database login is rejected (BLOCKERS.md, item 0). Old version; deploys every push to `main` |
| Database | MongoDB Atlas M0 | | In use |

Variables, names only. Render: ENV, MONGO_URI, MONGO_DB, JWT_SECRET, CORS_ORIGINS, ONNX_THREADS, PROXY_SECRET (new), ADMIN_TOKEN (optional). Vercel: PROXY_SECRET (new).
