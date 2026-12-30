"""Loading time, time per photo and memory of the recognition part, on this computer's CPU.

    cd backend && python ../experiments/performance.py
"""
import json
import platform
import resource
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

t0 = time.perf_counter()
from app.ml.pipeline import FoodRecognizer  # noqa: E402
from app.ml.preprocess import decode_image  # noqa: E402

foods = json.loads((BACKEND / "data" / "foods.json").read_text(encoding="utf-8"))["foods"]
imported = time.perf_counter()
rec = FoodRecognizer(BACKEND / "models", foods, BACKEND / "artifacts", threads=2)
loaded = time.perf_counter()
photo = (BACKEND / "tests/fixtures/pizza.jpg").read_bytes()


def timed(multi: bool, n: int = 60) -> dict:
    ms = []
    for _ in range(n):
        t = time.perf_counter()
        rec.analyse(decode_image(photo), multi=multi)
        ms.append((time.perf_counter() - t) * 1000)
    ms = sorted(ms[5:])   # the first ones warm up
    return {"median_ms": round(statistics.median(ms), 1), "p95_ms": round(ms[int(len(ms) * .95)], 1), "runs": len(ms)}


out = {"measured_at": datetime.now(UTC).isoformat(timespec="seconds"), "model": rec.cfg["version"], "threads": 2,
       "machine": platform.machine(), "import_s": round(imported - t0, 2), "load_model_s": round(loaded - imported, 2),
       "one_photo": timed(False), "one_photo_and_search_for_other_dishes": timed(True),
       "peak_memory_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024),
       "vision_model_mb": round((BACKEND / "models" / rec.encoder.vision_file).stat().st_size / 1e6)}
d = ROOT / "experiments" / "results" / f"{datetime.now(UTC):%Y-%m-%d}_performance"
d.mkdir(parents=True, exist_ok=True)
(d / "metrics.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=1))
