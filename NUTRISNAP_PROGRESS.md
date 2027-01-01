# Progress (1 January 2027)

**Start of a session:** read this file and [PROJECT_AUDIT.md](PROJECT_AUDIT.md), check `git status` and the real state, then continue at "Next".

- **Stage:** released on 30 December 2026, library updates released on 31 December and 1 January, all tested on the live site.
- **Branch:** pull requests #3, #9 and #13 are merged into `main`. New work goes on `cleanup-2026-12` and needs a new pull request.
- **Architecture:** React on Vercel → FastAPI on Render → MongoDB Atlas; CLIP plus a classifier trained here ([details](docs/PROJECT_ARCHITECTURE.md)).

**Completed last:** sugar and saturated fat, "not known" instead of 0, paneer values corrected, F1 per dish and confusion matrix, test with damaged and
non-food images, tablet check, the documents of the new brief. Everything before: [project/TASK_TRACKER.md](project/TASK_TRACKER.md).

**Files changed:** `git diff --stat main...cleanup-2026-12`

**Tests:** backend 131, frontend 44 and the browser test passed on 31 December ([report](docs/TESTING_REPORT.md)).

**Known bugs:** none. Looking for several dishes makes a photo take about 3.7 s on the free server (1.2 s without).

**Incomplete:** finding every dish on a thali (21%); nothing else that can be done without the owner.

**Next:** the remaining points in [project/BLOCKERS.md](project/BLOCKERS.md), all for the owner.

**Deployment:** [project/DEPLOYMENT_STATUS.md](project/DEPLOYMENT_STATUS.md)
