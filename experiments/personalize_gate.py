"""Tune when personalisation may change a result (B10), without touching the test split.

    cd backend && python ../experiments/personalize_gate.py

The old gate (nearest corrected photo at cosine >= 0.72) let personalisation act on almost every photo.
Memory: train photos the app model got wrong, labelled with the true dish (what a user would have
corrected). The gate also looks at how sure the model is. It is chosen on val and scored once on test. Scenarios: 10 random corrections (a new
user; mean over 20 draws), up to 3 per class, and all of them.
"""
from __future__ import annotations

import itertools
import json
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ml import personalize  # noqa: E402
from app.ml.pipeline import FoodRecognizer  # noqa: E402
from ml.embeddings import embed_rows, load_set  # noqa: E402

BACKEND = ROOT / "backend"
OLD = {"min_sim": 0.72, "full_sim": 0.90, "max_alpha": 0.7, "sure_at": 1.01}   # sure_at above 1: never used
MAX_HARM = 0.005   # at most 0.5% of val photos may go from right to wrong


def run(P, E, accept, mem, labels, g, chunk_sims=None):
    """Top-1 with this gate, share of photos it acted on, right->wrong and wrong->right shares."""
    sims = chunk_sims if chunk_sims is not None else E @ mem.T
    idx = np.argsort(-sims, axis=1)[:, :personalize.K]
    s = np.take_along_axis(sims, idx, 1)
    ok = s >= g["min_sim"]
    w = np.where(ok, np.exp((s - s[:, :1]) / personalize.TAU), 0.0)
    # stay out when the model is sure, unless the photo is nearly the same as a corrected one
    fired = ok.any(1) & ((P.max(1) < g["sure_at"]) | (s[:, 0] >= g["full_sim"]))
    w /= np.clip(w.sum(1, keepdims=True), 1e-12, None)
    knn = np.zeros_like(P)
    for k in range(idx.shape[1]):
        np.add.at(knn, (np.arange(len(P)), labels[idx[:, k]]), w[:, k])
    span = max(g["full_sim"] - g["min_sim"], 1e-6)
    a = np.where(fired, g["max_alpha"] * np.clip((s[:, 0] - g["min_sim"]) / span, 0, 1), 0)[:, None]
    Q = (1 - a) * P + a * knn
    before = accept[np.arange(len(P)), P.argmax(1)]
    after = accept[np.arange(len(P)), Q.argmax(1)]
    return np.array([after.mean(), fired.mean(), (before & ~after).mean(), (~before & after).mean()])


def main() -> None:
    foods = json.loads((BACKEND / "data" / "foods.json").read_text(encoding="utf-8"))["foods"]
    rec = FoodRecognizer(BACKEND / "models", foods, BACKEND / "artifacts", threads=2)
    index = {f: i for i, f in enumerate(rec.ids)}
    rows, embs = [], []
    for name in ("food101", "indianfoods"):
        r = load_set(name)
        rows += r
        embs.append(embed_rows(rec.encoder, r, name)[0])
    E = np.concatenate(embs)
    P = rec.base_probs(E)[1]
    split = np.array([r["split"] for r in rows])
    accept = np.zeros(P.shape, bool)
    for i, r in enumerate(rows):
        accept[i, [index[a] for a in r["accept"]]] = True
    primary = np.array([index[r["accept"][0]] for r in rows])
    tr = np.where(split == "train")[0]
    wrong = tr[~accept[tr, P[tr].argmax(1)]]
    per = defaultdict(list)
    for i in wrong:
        per[primary[i]].append(i)
    rng = np.random.default_rng(42)
    scenarios = {"10_random_corrections": [rng.choice(wrong, 10, replace=False) for _ in range(20)],
                 "up_to_3_per_class": [np.array([i for v in per.values() for i in v[:3]])],
                 "all_corrections": [wrong]}
    sets = {s: np.where(split == s)[0] for s in ("val", "test")}
    sims = {(s, n, k): E[ix] @ E[m].T for s, ix in sets.items() for n, ms in scenarios.items() for k, m in enumerate(ms)}

    def score(s, g):
        ix = sets[s]
        return {n: np.mean([run(P[ix], E[ix], accept[ix], E[m], primary[m], g, sims[s, n, k])
                            for k, m in enumerate(ms)], axis=0) for n, ms in scenarios.items()}

    grid = [{"min_sim": a, "full_sim": b, "max_alpha": c, "sure_at": d} for a, b, c, d in itertools.product(
        (0.72, 0.76, 0.80, 0.84, 0.88), (0.88, 0.90, 0.92, 0.95), (0.5, 0.6, 0.7, 0.8),
        (0.5, 0.6, 0.7, 0.8, 0.9, 1.01)) if b > a]
    val = [(g, score("val", g)) for g in grid]
    allowed = [(g, r) for g, r in val if max(x[2] for x in r.values()) <= MAX_HARM]
    # best mean top-1 over the three scenarios; within 0.1 point, the gate that acts least often
    top = max(np.mean([x[0] for x in r.values()]) for _, r in allowed)
    close = [(g, r) for g, r in allowed if np.mean([x[0] for x in r.values()]) >= top - 0.001]
    best = min(close, key=lambda t: np.mean([x[1] for x in t[1].values()]))[0]

    def show(r):
        return {n: dict(zip(("top1", "acted_on", "right_to_wrong", "wrong_to_right"), [round(float(v), 4) for v in x]))
                for n, x in r.items()}
    out = {"measured_at": datetime.now(UTC).isoformat(timespec="seconds"), "app_model": rec.card.get("run_id"),
           "rule": f"best mean val top-1 with at most {MAX_HARM:.1%} of val photos going from right to wrong; "
                   "within 0.1 point, the gate that acts least often",
           "gates_tried": len(grid), "old": OLD, "chosen": best,
           "top1_without": {s: round(float(accept[ix, P[ix].argmax(1)].mean()), 4) for s, ix in sets.items()},
           "val": {"old": show(score("val", OLD)), "chosen": show(score("val", best))},
           "test": {"old": show(score("test", OLD)), "chosen": show(score("test", best))}}
    d = ROOT / "experiments" / "results" / f"{datetime.now(UTC):%Y-%m-%d}_personalize-gate"
    d.mkdir(parents=True, exist_ok=True)
    (d / "metrics.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
