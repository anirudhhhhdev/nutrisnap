# Waiting for the owner

0. **The live API is down** (seen 27 December 2026, still so at 08:50 UTC after two attempts to correct the login; it worked on 19 December). MongoDB Atlas answers `bad auth : authentication failed`, so the API stops at startup. Fix: new password for the database user in Atlas, then update `MONGO_URI` on Render.

1. PROXY_SECRET on Render and Vercel, and a way to deploy the website (docs/DEPLOYMENT.md, "Updating the live app").
2. Which GitHub account is the public one (links now use anirudhhhhdev).
3. May values from IFCT 2017 be used? Its licence is unclear.
4. B8: which photos the model may be trained on. The measurements come first.
5. Optional: an email provider for password reset.
6. Photos saved before the update have no expiry date. `backend/scripts/expire_old_photos.py --apply` changes production data and needs a yes.
