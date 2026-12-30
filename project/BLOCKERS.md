# Waiting for the owner

1. Change the database password once more (the current one was sent in a chat) and update `MONGO_URI` on Render.
2. Photos saved before the release have no expiry date. `backend/scripts/expire_old_photos.py --apply` deletes them after 24 hours. It changes production data and needs a yes.
3. Try the camera once on a real phone.
4. Which GitHub account is the public one (links now use anirudhhhhdev).
5. Optional: connect Vercel to GitHub, so the website deploys itself. Optional: an email provider for password reset.
