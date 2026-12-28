"""Does shrinking a photo in the browser (short side 512 px, JPEG 0.92) change the answer? (B6)

    cd backend && python ../experiments/browser_resize.py ORIGINALS SHRUNK

ORIGINALS: licensed test photos downloaded at 1280 px wide (file names: manifest name with "/" -> "__").
SHRUNK: the same files after the app's own prepareImage (frontend/src/lib/image.ts) in Chromium.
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
from app.ml.preprocess import decode_image  # noqa: E402
from ml.embeddings import load_licensed  # noqa: E402

big, small = map(Path, sys.argv[1:3])
foods = json.loads((BACKEND / "data" / "foods.json").read_text(encoding="utf-8"))["foods"]
rec = FoodRecognizer(BACKEND / "models", foods, BACKEND / "artifacts", threads=4)
accept = {r["row_id"].replace("/", "__"): set(r["accept"]) for r in load_licensed()}
rows, kb = [], []
for p in sorted(big.iterdir()):
    a, b = ((d / p.name).read_bytes() for d in (big, small))
    ea, eb = rec.encoder.embed_images([decode_image(a), decode_image(b)])
    pa, pb = rec.base_probs(np.stack([ea, eb]))[1]
    ia, ib = pa.argmax(), pb.argmax()
    thr = rec.cfg["abstain_below"]
    rows.append((float(ea @ eb), ia == ib, rec.ids[ia] in accept[p.name], rec.ids[ib] in accept[p.name],
                 abs(pa.max() - pb.max()), (pa.max() >= thr) == (pb.max() >= thr)))
    kb.append((len(a) / 1024, len(b) / 1024))
cos, same, ok_a, ok_b, dc, same_decision = map(np.array, zip(*rows))
out = {"measured_at": datetime.now(UTC).isoformat(timespec="seconds"), "app_model": rec.card.get("run_id"),
       "photos": len(rows), "same_top_answer": round(float(same.mean()), 4),
       "same_sure_or_unsure": round(float(same_decision.mean()), 4),
       "top1_original": round(float(ok_a.mean()), 4), "top1_shrunk": round(float(ok_b.mean()), 4),
       "median_cosine": round(float(np.median(cos)), 4), "median_confidence_change": round(float(np.median(dc)), 4),
       "median_kb": {"original": round(float(np.median([k[0] for k in kb]))), "shrunk": round(float(np.median([k[1] for k in kb])))}}
d = ROOT / "experiments" / "results" / f"{datetime.now(UTC):%Y-%m-%d}_browser-resize"
d.mkdir(parents=True, exist_ok=True)
(d / "metrics.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
