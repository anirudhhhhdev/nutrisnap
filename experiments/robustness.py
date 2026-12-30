"""What does the app do with bad photos and with things that are no photo of food?

    cd backend && python ../experiments/robustness.py

1. The licensed test photos again, each damaged in one way (blur, darkness, noise ...).
2. The licensed non-food test photos, by kind (people, animals, vehicles ...).
3. Images made here: blank, noise, text pages; and screenshots of this app without a food photo.
Nothing is tuned here.
"""
from __future__ import annotations

import io
import json
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.ml.pipeline import FoodRecognizer  # noqa: E402
from app.ml.preprocess import decode_image, quality_warnings  # noqa: E402
from ml.embeddings import load_set  # noqa: E402

rng = np.random.default_rng(42)
foods = json.loads((BACKEND / "data" / "foods.json").read_text(encoding="utf-8"))["foods"]
rec = FoodRecognizer(BACKEND / "models", foods, BACKEND / "artifacts", threads=4)
NOT_FOOD, UNSURE = rec.cfg["not_food_below"], rec.cfg["abstain_below"]
KIND = {"Dogs": "animals", "Cats": "animals", "Red automobiles": "vehicles", "Bicycles": "vehicles",
        "Portrait photographs": "people", "Buildings": "buildings", "Documents": "documents",
        "Empty plates": "empty plates and kitchen things", "Cutlery": "empty plates and kitchen things",
        "Cookware": "empty plates and kitchen things", "Landscapes": "nature", "Flowers": "nature",
        "Trees": "nature", "Rocks": "nature"}


def blur(share):
    return lambda im: im.filter(ImageFilter.GaussianBlur(min(im.size) * share))


def noisy(im):
    a = np.asarray(im, dtype=np.float32)
    return Image.fromarray(np.clip(a + rng.normal(0, 40, a.shape), 0, 255).astype(np.uint8))


def jpeg(im):
    b = io.BytesIO()
    im.save(b, "JPEG", quality=8)
    return Image.open(b).convert("RGB")


def tiny(im):
    im = im.copy()
    im.thumbnail((64, 64))
    return im


DAMAGE = {"original": lambda im: im, "light blur (0.5% of the short side)": blur(.005), "blur (1.5%)": blur(.015),
          "strong blur (4%)": blur(.04), "dark (25% brightness)": lambda im: ImageEnhance.Brightness(im).enhance(.25),
          "overexposed (220%)": lambda im: ImageEnhance.Brightness(im).enhance(2.2), "noise": noisy,
          "strong JPEG compression (quality 8)": jpeg, "64 pixels": tiny, "turned by 90 degrees": lambda im: im.rotate(90, expand=True)}


def run(images: list[Image.Image]):
    E = np.concatenate([rec.encoder.embed_images(images[i:i + 16]) for i in range(0, len(images), 16)])
    return rec.base_probs(E)[1], rec.encoder.food_score(E)


def decisions(P, fs) -> dict:
    nf = fs < NOT_FOOD
    sure = ~nf & (P.max(1) >= UNSURE)
    return {"said_not_food": round(float(nf.mean()), 4), "said_unsure": round(float((~nf & ~sure).mean()), 4),
            "gave_a_food": round(float(sure.mean()), 4)}


rows = [r for r in load_set("licensed") if r["split"] == "test"]
food = [r for r in rows if r["accept"] and set(r["accept"]) <= set(rec.ids)]
photos = [decode_image(r["image"]) for r in food]
damaged = {}
for name, f in DAMAGE.items():
    ims = [f(im) for im in photos]
    P, fs = run(ims)
    hits = np.array([[rec.ids[j] in r["accept"] for j in np.argsort(-p)[:5]] for p, r in zip(P, food)])
    sure = (fs >= NOT_FOOD) & (P.max(1) >= UNSURE)
    warned = np.mean([bool(quality_warnings(im)) for im in ims])
    damaged[name] = {"top1": round(float(hits[:, 0].mean()), 4), "top5": round(float(hits.any(1).mean()), 4),
                     **decisions(P, fs), "right_when_it_gave_a_food": round(float(hits[sure, 0].mean()), 4) if sure.any() else None,
                     "photo_warning_shown": round(float(warned), 4)}
    print(name, damaged[name], flush=True)

category = {i["file"]: i["category"] for i in json.loads((BACKEND / "ml/licensed/manifest.json").read_text(encoding="utf-8"))["items"]}
kinds = defaultdict(list)
for r in rows:
    if r["source_class"] == "not-food":
        kinds[KIND.get(category[r["row_id"]], "other objects")].append(decode_image(r["image"]))


def page(k: int) -> Image.Image:
    im = Image.new("RGB", (620, 877), "white")
    d = ImageDraw.Draw(im)
    words = "the report shows total for each month and lists open items with date name number status".split()
    for y in range(50, 830, 14 + 2 * (k % 6)):
        d.text((40, y), " ".join(rng.choice(words, 12)), fill="black", font=ImageFont.load_default(10 + k % 6))
    return im


made = {"one plain colour": [Image.new("RGB", (400, 300), c) for c in
                             ("white", "black", "grey", "red", "green", "blue", "yellow", "orange", "brown", "beige")],
        "random noise": [Image.fromarray(rng.integers(0, 256, (300, 400, 3), dtype=np.uint8)) for _ in range(10)],
        "pages of text": [page(k) for k in range(12)],
        "screenshots of this app": [Image.open(ROOT / "docs/screenshots" / f"{n}.png").convert("RGB") for n in
                                    ("diary-desktop", "diary-mobile", "model-desktop", "trends-desktop", "trends-mobile")]}
other = {k: {"images": len(v), **decisions(*run(v))} for k, v in {**dict(sorted(kinds.items())), **made}.items()}
total = [im for v in kinds.values() for im in v]
other["all non-food photos"] = {"images": len(total), **decisions(*run(total))}
print(json.dumps(other, indent=1))
out = ROOT / "experiments" / "results" / f"{datetime.now(UTC):%Y-%m-%d}_robustness"
out.mkdir(parents=True, exist_ok=True)
(out / "metrics.json").write_text(json.dumps(
    {"measured_at": datetime.now(UTC).isoformat(timespec="seconds"), "model": rec.cfg["version"], "food_photos": len(food),
     "not_food_below": NOT_FOOD, "unsure_below": UNSURE, "damaged_food_photos": damaged, "not_food": other}, indent=2))
