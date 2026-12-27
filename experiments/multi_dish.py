"""How many dishes of a thali does the app find? (B3)

    cd backend && python ../experiments/multi_dish.py

Photos: Commons category "Thali", dishes labelled by eye (ml/licensed/thali_labels.json).
A dish counts as found when any of its accepted ids is in the list. Compared:

  top1, top5       the normal answer for the whole photo
  app              what the app shows: top 5 plus up to 3 dishes from the 5 fixed crops
  crops_top5       5 dishes ranked by their highest probability in the whole photo and the 5 crops
  grid_top5        the same with 14 crops (2x2, 3x3 and centre); needs 14 more model runs

marked: the user marks one dish and only that part is recognised ("Add another item from this photo").
The boxes were drawn by hand, also before any model ran.
"""
from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.ml.pipeline import FoodRecognizer  # noqa: E402
from app.ml.preprocess import crops, decode_image  # noqa: E402


def grid(img):
    w, h = img.size
    a = [k * 0.25 for k in range(3)]
    return [img.crop((int(x * w), int(y * h), int((x + .5) * w), int((y + .5) * h))) for y in a for x in a]


def main() -> None:
    foods = json.loads((BACKEND / "data" / "foods.json").read_text(encoding="utf-8"))["foods"]
    rec = FoodRecognizer(BACKEND / "models", foods, BACKEND / "artifacts", threads=4)
    labels = json.loads((BACKEND / "ml" / "licensed" / "thali_labels.json").read_text(encoding="utf-8"))
    boxes, labels = labels["boxes"], labels["photos"]
    found = {k: [] for k in ("top1", "top5", "app", "crops_top5", "grid_top5")}
    size, extra, extra_ok = [], 0, 0
    for file, dishes in labels.items():
        img = decode_image((BACKEND / "ml" / "licensed" / "images" / file).read_bytes())
        a = rec.analyse(img)
        whole = a.probs[None]
        P = np.concatenate([whole, rec.base_probs(rec.encoder.embed_images(crops(img)))[1]])
        G = np.concatenate([P, rec.base_probs(rec.encoder.embed_images(grid(img)))[1]])
        also = [i for i, _, _ in a.also_detected]
        lists = {"top1": a.order[:1], "top5": a.order[:5], "app": a.order[:5] + also,
                 "crops_top5": np.argsort(-P.max(0))[:5], "grid_top5": np.argsort(-G.max(0))[:5]}
        for name, idx in lists.items():
            shown = {rec.ids[i] for i in idx}
            found[name] += [bool(shown & set(d)) for d in dishes]
        size.append(len(lists["app"]))
        every = {x for d in dishes for x in d}
        extra += len(also)
        extra_ok += sum(rec.ids[i] in every for i in also)
    marked = []
    for file, bs in boxes.items():
        img = decode_image((BACKEND / "ml" / "licensed" / "images" / file).read_bytes())
        parts = [img.crop(tuple(int(v * s) for v, s in zip(b["box"], img.size * 2))) for b in bs]
        for b, p in zip(bs, rec.base_probs(rec.encoder.embed_images(parts))[1]):
            hit = [rec.ids[i] in b["accept"] for i in np.argsort(-p)[:5]]
            marked.append((hit[0], any(hit)))
    out = {"measured_at": datetime.now(UTC).isoformat(timespec="seconds"), "app_model": rec.card.get("run_id"),
           "photos": len(labels), "dishes": len(found["top1"]),
           "share_of_dishes_found": {k: round(float(np.mean(v)), 4) for k, v in found.items()},
           "app_list_length_mean": round(float(np.mean(size)), 2),
           "also_detected": {"shown": extra, "on_the_plate": extra_ok},
           "marked": {"dishes": len(marked), "top1": round(float(np.mean([m[0] for m in marked])), 4),
                      "top5": round(float(np.mean([m[1] for m in marked])), 4)}}
    d = ROOT / "experiments" / "results" / f"{datetime.now(UTC):%Y-%m-%d}_multi-dish"
    d.mkdir(parents=True, exist_ok=True)
    (d / "metrics.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
