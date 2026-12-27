"""Which trained part should the app use? Options compared on the same photos (B8).

    cd backend && python ../experiments/licensing_options.py

  shipped          the current app: linear probe trained on Food-101 + Indian Food Images (research
                   photos of unclear licence)
  zero_shot        CLIP only, no training photos
  licensed_probe   linear probe trained only on openly licensed Commons photos
  licensed_tip     zero-shot plus a class-balanced Tip-Adapter cache of the same licensed photos
  both_probe       probe trained on both sets (same licence question as "shipped"; for reference)

Settings are chosen on the licensed val photos; test photos are only scored. Every option is scored twice:

  top1          dishes the option has training photos for (and the few it has none for)
  hidden_top1   the same dishes when a fifth of them at a time is left out of the training photos. The
                app knows ~190 dishes and has photos of ~70, so an option that simply favours the dishes
                it has photos of looks good on top1 and is bad in the app; this number shows it.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from itertools import repeat
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.ml.adapter import TipAdapter  # noqa: E402
from app.ml.calibration import apply_temperature, fit_temperature, reliability, softmax, top1  # noqa: E402
from app.ml.clip_model import LOGIT_SCALE  # noqa: E402
from app.ml.pipeline import FoodRecognizer, hybrid_log  # noqa: E402
from app.ml.probe import train_probe  # noqa: E402
from ml.embeddings import embed_rows, load_set  # noqa: E402

NEAR_DUPLICATE = 0.96   # cosine; same scene photographed twice
FOLDS = 5
C_GRID = (10, 30, 100, 300)
W_GRID = (0.25, 0.5, 1, 1.5, 2, 3)
ALPHAS, BETAS = (0.5, 1, 2, 3, 5, 8, 12, 20), (0.5, 1, 2, 5.5, 10)
PAIRS = {"masala-dosa": "aloo-paratha", "kathi-roll": "shawarma", "naan": "aloo-paratha"}  # B11: dish -> wrong answer


def load(rec: FoodRecognizer) -> dict:
    out = {}
    for name in ("licensed", "food101", "indianfoods", "commons"):
        rows = load_set(name)
        E, _ = embed_rows(rec.encoder, rows, name)
        keep = [i for i, r in enumerate(rows) if r["accept"] and set(r["accept"]) <= set(rec.ids)]  # one known dish
        out[name] = ([rows[i] for i in keep], E[keep])
    return out


def main() -> None:
    foods = json.loads((BACKEND / "data" / "foods.json").read_text(encoding="utf-8"))["foods"]
    rec = FoodRecognizer(BACKEND / "models", foods, BACKEND / "artifacts", threads=3)
    ids, index = np.array(rec.ids), {f: i for i, f in enumerate(rec.ids)}
    data = load(rec)
    rows, E = data["licensed"]
    split = np.array([r["split"] for r in rows])
    te = np.where(split == "test")[0]
    # train/val photos nearly identical to a test photo are dropped, and val photos nearly identical to train
    dup = (E @ np.concatenate([E[te], data["commons"][1]]).T).max(1) >= NEAR_DUPLICATE
    tr = np.where((split == "train") & ~dup)[0]
    va = np.where((split == "val") & ~dup)[0]
    va = va[(E[va] @ E[tr].T).max(1) < NEAR_DUPLICATE]
    old_rows = data["food101"][0] + data["indianfoods"][0]
    old_E = np.concatenate([data["food101"][1], data["indianfoods"][1]])
    old_split = np.array([r["split"] for r in old_rows])
    ot, ox = np.where(old_split == "test")[0], np.where(old_split == "train")[0]

    evals = {"licensed_val": ([rows[i] for i in va], E[va]), "licensed_test": ([rows[i] for i in te], E[te]),
             "old_test": ([old_rows[i] for i in ot], old_E[ot]), "commons_79": data["commons"]}
    acc, zs = {}, {}
    for k, (rs, X) in evals.items():
        acc[k] = np.zeros((len(rs), len(ids)), bool)
        for i, r in enumerate(rs):
            acc[k][i, [index[a] for a in r["accept"]]] = True
        zs[k] = softmax(LOGIT_SCALE * X @ rec.encoder.label_matrix.T)
    y = np.array([rows[i]["accept"][0] for i in tr])
    y_old = np.array([old_rows[i]["accept"][0] for i in ox])

    seen = np.unique(y)
    fold_of = {c: i % FOLDS for i, c in enumerate(np.random.default_rng(42).permutation(seen))}
    hidden = [np.array([c for c in seen if fold_of[c] == f]) for f in range(FOLDS)]
    keep = [np.ones(len(tr), bool)] + [~np.isin(y, h) for h in hidden]
    rows_hidden = {}   # photos whose dish is hidden in this fold (every accepted dish)
    for k, A in acc.items():
        rows_hidden[k] = [A[:, np.isin(ids, h)].any(1) & ~A[:, np.isin(ids, np.setdiff1d(seen, h))].any(1) for h in hidden]

    def right(P, k):
        return acc[k][np.arange(len(P)), P.argmax(1)]

    def score(make, k):
        """make(version, k) -> probabilities; version 0 has all training photos, 1..FOLDS hide a fifth."""
        h = np.concatenate([right(make(f + 1, k), k)[m] for f, m in enumerate(rows_hidden[k])])
        return float(right(make(0, k), k).mean()), float(h.mean())

    def choose(candidates):
        """Best mean of top1 and hidden_top1 on val; the first (weakest) candidate wins ties."""
        s = [(np.mean(score(make, "licensed_val")), c, make) for c, make in candidates]
        top = max(v for v, _, _ in s)
        return next((c, make) for v, c, make in s if v >= top - 1e-9)

    def probe_candidates(X, labels, versions):
        jobs = [(C, m) for C in C_GRID for m in versions]
        with ProcessPoolExecutor(4) as pool:
            fits = list(pool.map(train_probe, [X[m] for _, m in jobs], [labels[m] for _, m in jobs],
                                 [C for C, _ in jobs], repeat(42), repeat(True)))
        for j, C in enumerate(C_GRID):
            ps = fits[j * len(versions):(j + 1) * len(versions)]
            full = {(v, k): p.expand(p.predict_proba(evals[k][1]), rec.ids) for v, p in enumerate(ps) for k in evals}
            masks = [np.isin(ids, p.classes) for p in ps]
            for w in W_GRID:
                yield {"C": C, "weight": w}, (lambda v, k, full=full, masks=masks, w=w:
                                              hybrid_log(zs[k], full[v, k], masks[v], w))

    def tip_candidates():
        lab = np.array([index[c] for c in y])
        for b in BETAS:
            cache = {}
            for v, m in enumerate(keep):
                t = TipAdapter.build(rec.encoder.label_matrix, E[tr][m], lab[m], beta=b)
                t.values = t.values / np.clip(t.values.sum(0), 1, None)
                has = t.values.any(0)
                for k in evals:
                    c = t.cache_logits(evals[k][1])
                    c[:, ~has] = c[:, has].mean(1, keepdims=True)   # no photos: neither helped nor punished
                    cache[v, k] = c
            for a in ALPHAS:
                yield {"alpha": a, "beta": b}, (lambda v, k, cache=cache, a=a:
                                                softmax(np.log(np.clip(zs[k], 1e-30, None)) + a * cache[v, k]))

    options = {"shipped": lambda v, k: rec.base_probs(evals[k][1])[1], "zero_shot": lambda v, k: zs[k]}
    chosen = {}
    chosen["licensed_probe"], options["licensed_probe"] = choose(probe_candidates(E[tr], y, keep))
    chosen["licensed_tip"], options["licensed_tip"] = choose(tip_candidates())
    both_keep = [np.r_[m, np.ones(len(ox), bool) if v == 0 else ~np.isin(y_old, hidden[v - 1])] for v, m in enumerate(keep)]
    chosen["both_probe"], options["both_probe"] = choose(
        probe_candidates(np.concatenate([E[tr], old_E[ox]]), np.r_[y, y_old], both_keep))

    def sets(k):
        return [set(np.where(a)[0]) for a in acc[k]]
    rng = np.random.default_rng(42)
    table = {}
    base = {k: right(options["shipped"](0, k), k).astype(float) for k in evals}
    for name, make in options.items():
        T = 1.0 if name == "shipped" else fit_temperature(make(0, "licensed_val"), sets("licensed_val"))
        table[name] = {}
        for k, (rs, _) in evals.items():
            P = make(0, k)
            ok = right(P, k)
            cls = np.array([r["dataset"] + r["source_class"] for r in rs])
            conf, corr = top1(apply_temperature(P, T), sets(k))
            d = ok - base[k]
            b = d[rng.integers(0, len(d), (2000, len(d)))].mean(1)   # paired bootstrap, 95% interval
            t = {"n": len(P), "top1": ok.mean(),
                 "hidden_top1": None if name == "shipped" else score(make, k)[1],
                 "top5": np.take_along_axis(acc[k], np.argsort(-P, 1)[:, :5], 1).any(1).mean(),
                 "macro_top1": np.mean([ok[cls == c].mean() for c in np.unique(cls)]),
                 "ece": reliability(conf, corr)[0]}
            t = {a: v if v is None or a == "n" else round(float(v), 4) for a, v in t.items()}
            t["top1_vs_shipped"] = [round(float(v), 4) for v in (d.mean(), *np.percentile(b, (2.5, 97.5)))]
            t["confusions"] = {}
            for dish, wrong in PAIRS.items():
                m = acc[k][:, index[dish]]
                if m.sum() >= 4:
                    t["confusions"][f"{dish} -> {wrong}"] = {
                        "n": int(m.sum()), "share": round(float((P[m].argmax(1) == index[wrong]).mean()), 3),
                        "top1": round(float(ok[m].mean()), 3)}
            table[name][k] = t
    out = {"measured_at": datetime.now(UTC).isoformat(timespec="seconds"), "shipped_run": rec.card.get("run_id"),
           "licensed_photos": {"train": len(tr), "val": len(va), "test": len(te), "dishes_in_train": len(seen),
                               "dropped_near_duplicates": len(rows) - len(tr) - len(va) - len(te)},
           "chosen_on_val": chosen, "results": table}
    d = ROOT / "experiments" / "results" / f"{datetime.now(UTC):%Y-%m-%d}_licensing-options"
    d.mkdir(parents=True, exist_ok=True)
    (d / "metrics.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: v for k, v in out.items() if k != "results"}))
    for name, r in table.items():
        for k, t in r.items():
            print(f"{name:15}{k:14}", {a: v for a, v in t.items() if a != "confusions"},
                  {p: (c["share"], c["top1"]) for p, c in t["confusions"].items()} if k == "old_test" else "")


if __name__ == "__main__":
    main()
