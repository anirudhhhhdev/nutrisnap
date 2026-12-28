"""The app model before and after, each with its own settings, on the same test photos.

    cd backend && python ../experiments/before_after.py [git revision of the old artifacts, default origin/main]
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.ml.pipeline import FoodRecognizer  # noqa: E402
from ml.embeddings import embed_rows, load_set  # noqa: E402

rev = sys.argv[1] if len(sys.argv) > 1 else "origin/main"
foods = json.loads((BACKEND / "data" / "foods.json").read_text(encoding="utf-8"))["foods"]
result = {}
with tempfile.TemporaryDirectory() as tmp:
    for f in ("recognizer.json", "probe_v1.npz", "probe_v1.json", "selfcheck.jpg", "selfcheck.json"):
        (Path(tmp) / f).write_bytes(subprocess.check_output(["git", "show", f"{rev}:backend/artifacts/{f}"], cwd=ROOT))
    for tag, folder in (("before", Path(tmp)), ("after", BACKEND / "artifacts")):
        rec = FoodRecognizer(BACKEND / "models", foods, folder, threads=3)
        thr = rec.cfg["abstain_below"]
        result[tag] = {"run": rec.card["run_id"], "abstain_below": thr}
        for name, sets in (("licensed_test", ["licensed"]), ("research_test", ["food101", "indianfoods"])):
            conf, right, top5 = [], [], []
            for s in sets:
                rows = load_set(s)
                E, _ = embed_rows(rec.encoder, rows, s)
                keep = [i for i, r in enumerate(rows) if r["split"] == "test" and r["accept"]
                        and set(r["accept"]) <= set(rec.ids)]
                for i, p in zip(keep, rec.base_probs(E[keep])[1]):
                    hits = [rec.ids[j] in rows[i]["accept"] for j in np.argsort(-p)[:5]]
                    conf.append(p.max())
                    right.append(hits[0])
                    top5.append(any(hits))
            conf, right, top5 = map(np.array, (conf, right, top5))
            m = conf >= thr
            result[tag][name] = {"photos": len(m), **{k: round(float(v), 4) for k, v in {
                "top1": right.mean(), "top5": top5.mean(), "answers_without_asking": m.mean(),
                "right_when_answering": right[m].mean(), "top5_when_unsure": top5[~m].mean()}.items()}}
out = {"measured_at": datetime.now(UTC).isoformat(timespec="seconds"), **result}
d = ROOT / "experiments" / "results" / f"{datetime.now(UTC):%Y-%m-%d}_before-after"
d.mkdir(parents=True, exist_ok=True)
(d / "metrics.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=1))
