"""Precision, recall and F1 for each dish, and the confusion matrix, for the app model on photos it never saw.

    cd backend && python ../experiments/class_report.py

A photo may allow several answers (a "biryani" photo: chicken, mutton or veg biryani). Its class is the dish
category of the photo; a right answer counts for that category, a wrong one for the category of the named food.
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.ml.pipeline import FoodRecognizer  # noqa: E402
from ml.embeddings import embed_rows, load_set  # noqa: E402

foods = json.loads((BACKEND / "data" / "foods.json").read_text(encoding="utf-8"))["foods"]
rec = FoodRecognizer(BACKEND / "models", foods, BACKEND / "artifacts", threads=2)
out = ROOT / "experiments" / "results" / f"{datetime.now(UTC):%Y-%m-%d}_class-report"
out.mkdir(parents=True, exist_ok=True)
result = {"measured_at": datetime.now(UTC).isoformat(timespec="seconds"), "model": rec.cfg["version"]}

for name, sets in (("licensed_test", ["licensed"]), ("research_test", ["food101", "indianfoods"])):
    true, pred, conf = [], [], []
    owner: dict[str, str] = {}   # food id -> photo category
    chosen = []
    for s in sets:
        rows = load_set(s)
        E, _ = embed_rows(rec.encoder, rows, s)
        keep = [i for i, r in enumerate(rows) if r["split"] == "test" and r["accept"] and set(r["accept"]) <= set(rec.ids)]
        for i in keep:
            for a in rows[i]["accept"]:
                owner.setdefault(a, rows[i]["source_class"])
        chosen += [(rows[i], p) for i, p in zip(keep, rec.base_probs(E[keep])[1])]
    for r, p in chosen:
        food = rec.ids[int(p.argmax())]
        true.append(r["source_class"])
        pred.append(r["source_class"] if food in r["accept"] else owner.get(food, "another food"))
        # a wrong answer whose food belongs to the same category still counts as wrong
        if pred[-1] == true[-1] and food not in r["accept"]:
            pred[-1] = "another food"
        conf.append(float(p.max()))
    true, pred = np.array(true), np.array(pred)
    classes = sorted(set(true))
    rows_out = []
    for c in classes:
        tp, fp, fn = ((true == c) & (pred == c)).sum(), ((true != c) & (pred == c)).sum(), ((true == c) & (pred != c)).sum()
        pr, re = tp / (tp + fp) if tp + fp else 0.0, tp / (tp + fn)
        rows_out.append({"dish": c, "photos": int(tp + fn), "precision": round(float(pr), 3), "recall": round(float(re), 3),
                         "f1": round(float(2 * pr * re / (pr + re)) if pr + re else 0.0, 3)})
    n = np.array([r["photos"] for r in rows_out])
    F = {k: np.array([r[k] for r in rows_out]) for k in ("precision", "recall", "f1")}
    big = n >= 10
    result[name] = {"photos": len(true), "dishes": len(classes), "accuracy": round(float((true == pred).mean()), 4),
                    **{f"macro_{k}": round(float(v.mean()), 4) for k, v in F.items()},
                    "weighted_f1": round(float((F["f1"] * n).sum() / n.sum()), 4),
                    "macro_f1_dishes_with_10_or_more_photos": {"dishes": int(big.sum()), "f1": round(float(F["f1"][big].mean()), 4)}}
    print(name, result[name])
    ranked = sorted((r for r in rows_out if r["photos"] >= 10), key=lambda r: r["f1"])
    print(" worst", ranked[:6], "\n best", ranked[-4:])
    with open(out / f"{name}_per_dish.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(rows_out[0]))
        w.writeheader()
        w.writerows(rows_out)
    cols = classes + ["another food"]
    M = np.zeros((len(classes), len(cols)))
    for t, p in zip(true, pred):
        M[classes.index(t), cols.index(p)] += 1
    M /= M.sum(1, keepdims=True)
    fig, ax = plt.subplots(figsize=(0.19 * len(cols) + 3, 0.19 * len(classes) + 3))
    im = ax.imshow(M, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(len(cols)), cols, rotation=90, fontsize=6)
    ax.set_yticks(range(len(classes)), classes, fontsize=6)
    ax.set(xlabel="the app's first suggestion", ylabel="dish on the photo", title=f"{name.replace('_', ' ')}: share of each dish's photos")
    fig.colorbar(im, shrink=0.5)
    fig.tight_layout()
    fig.savefig(out / f"{name}_confusion.png", dpi=130)
(out / "metrics.json").write_text(json.dumps(result, indent=2))
