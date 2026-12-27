# Decisions

- The int8 vision model is built with `reduce_range`, because without it answers were wrong on Render's processors. A startup self-check guards this.
- Portion size is chosen by the user. A photo can't show weight, so the app doesn't pretend.
- Personalisation steps in only when the model is unsure or the photo is nearly the same (B10). It costs people with many corrections about 1.5 points of accuracy, and changes far fewer right answers into wrong ones.
- `package-lock.json` and pinned Python requirements are committed; model files have a fixed revision and checksums.
- Photos are stored for 24 hours only.
