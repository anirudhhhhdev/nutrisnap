# Decisions

- The int8 vision model is built with `reduce_range`, because without it answers were wrong on Render's processors. A startup self-check guards this.
- Portion size is chosen by the user. A photo can't show weight, so the app doesn't pretend.
- Personalisation steps in only when the model is unsure or the photo is nearly the same (B10). It costs people with many corrections about 1.5 points of accuracy, and changes far fewer right answers into wrong ones.
- `package-lock.json` and pinned Python requirements are committed; model files have a fixed revision and checksums.
- Photos are stored for 24 hours only.
- The model is trained only on openly licensed photos. The research sets are used only for testing (B8, approved by the owner on 30 December 2026).
- A dish without its own USDA record is calculated from a written recipe with USDA ingredient values and shown as approximate, never as verified.
- Paneer uses USDA's queso fresco record, because USDA's own paneer record (22.5 g carbohydrate) can't be right for a fresh cheese.
- A value USDA doesn't have is "not known", never 0, unless it could change the dish by at most 0.5 g per 100 g.
- Hints for other dishes on a plate stay strict: a lower limit found a few more dishes but showed wrong hints on many single-dish photos.
