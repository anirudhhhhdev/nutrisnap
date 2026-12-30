# Progress (30 December 2026)

**Start of a session:** read this file and [PROJECT_AUDIT.md](PROJECT_AUDIT.md), check `git status` and the real state, then continue at "Next".

- **Stage:** built and tested. Release approved; waiting for the database login.
- **Branch:** `cleanup-2026-12`, draft pull request #3. Nothing is merged or deployed.
- **Architecture:** React on Vercel → FastAPI on Render → MongoDB Atlas; CLIP plus a classifier trained here ([details](docs/PROJECT_ARCHITECTURE.md)).

**Completed last:** sugar and saturated fat, "not known" instead of 0, paneer values corrected, F1 per dish and confusion matrix, test with damaged and
non-food images, tablet check, the documents of the new brief. Everything before: [project/TASK_TRACKER.md](project/TASK_TRACKER.md).

**Files changed:** `git diff --stat main...cleanup-2026-12`

**Tests:** backend 131, frontend 44 and the browser test passed on 30 December ([report](docs/TESTING_REPORT.md)).

**Known bugs:** the live API is down, because the database login is rejected. None known in the new version.

**Incomplete:** finding every dish on a thali (21%); nothing else that can be done without the owner or the live site.

**Next:**
1. Owner: correct `MONGO_URI` on Render and choose "Save and deploy" ([project/BLOCKERS.md](project/BLOCKERS.md)).
2. The owner approved the release and the licensed model on 30 December, for when the database login works. So once `/api/health` answers `ok`, follow [project/NEXT_ACTIONS.md](project/NEXT_ACTIONS.md).

**Deployment:** [project/DEPLOYMENT_STATUS.md](project/DEPLOYMENT_STATUS.md)
