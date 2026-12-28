# Waiting for the owner

0. **The live API is down** (seen 27 December 2026, still so on 28 December 09:38 UTC; it worked on 19 December). MongoDB Atlas answers `bad auth : authentication failed`, so the API stops at startup. Fix: new password for the database user in Atlas, then update `MONGO_URI` on Render.

1. PROXY_SECRET on Render and Vercel, and a way to deploy the website (docs/DEPLOYMENT.md, "Updating the live app").
2. Which GitHub account is the public one (links now use anirudhhhhdev).
3. (Settled without IFCT 2017: USDA data covers every ingredient.)
4. B8: confirm the model trained only on openly licensed photos (measurements in docs/RESULTS.md).
5. Optional: an email provider for password reset.
6. Photos saved before the update have no expiry date. `backend/scripts/expire_old_photos.py --apply` changes production data and needs a yes.
