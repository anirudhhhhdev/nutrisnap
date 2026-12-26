import asyncio
import io
import logging
import time
from datetime import datetime, timedelta, timezone

import numpy as np
from bson import Binary
from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from PIL import Image

from . import ratelimit
from .config import get_settings
from .db import get_db
from .demo import is_demo, writer
from .foods import by_id, catalogue, public_food
from .meals import oid
from .ml.pipeline import Analysis, FoodRecognizer
from .ml.preprocess import ImageRejected, decode_image
from .security import current_user
from .services.nutrition import meal_type_for_hour

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["recognition"])
THUMB_PX = 480
INFERENCE_TIMEOUT_S = 20
PHOTO_LIFETIME = timedelta(hours=24)

_recognizer: FoodRecognizer | None = None
_load_error: str | None = None


def load_model() -> None:
    global _recognizer, _load_error
    s = get_settings()
    try:
        _recognizer = FoodRecognizer(s.model_dir, catalogue(), s.artifacts_dir, s.onnx_threads)
        _load_error = None
    except Exception as e:  # missing/corrupt model files - the rest of the app still works
        _recognizer, _load_error = None, f"{type(e).__name__}: {e}"
        log.warning("food recognition disabled: %s (run `python -m scripts.download_models`)", _load_error)


def model_state() -> dict:
    return {"loaded": _recognizer is not None, "error": _load_error}


def recognizer() -> FoodRecognizer:
    if _recognizer is None:
        raise HTTPException(503, "Food recognition model is not loaded. Run `python -m scripts.download_models` and restart.")
    return _recognizer


def make_thumb(img: Image.Image) -> bytes:
    t = img.copy()
    t.thumbnail((THUMB_PX, THUMB_PX))
    buf = io.BytesIO()
    t.save(buf, "JPEG", quality=82, optimize=True)  # re-encoding also drops EXIF (location etc.)
    return buf.getvalue()


def analyse_sync(rec: FoodRecognizer, data: bytes, multi: bool, memory):
    img = decode_image(data)
    return img, rec.analyse(img, memory=memory, multi=multi), make_thumb(img)


@router.get("/recognize/status")
async def model_status():
    return {"loaded": _recognizer is not None, "classes": len(_recognizer.ids) if _recognizer else 0,
            "error": _load_error}


@router.get("/model")
async def model_info():
    """Model card: what the recognizer is, how it was evaluated, and its limits."""
    if _recognizer is None:
        return {"loaded": False, "error": _load_error}
    return {"loaded": True, **_recognizer.model_card()}


async def read_upload(request: Request, image: UploadFile) -> bytes:
    s = get_settings()
    limit = int(s.max_upload_mb * 1024 * 1024)
    if int(request.headers.get("content-length") or 0) > limit + 1024 * 64:
        raise HTTPException(413, f"Image is larger than {s.max_upload_mb:g} MB")
    data = await image.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"Image is larger than {s.max_upload_mb:g} MB")
    return data


async def run_model(rec: FoodRecognizer, data: bytes, multi: bool, memory):
    try:
        return await asyncio.wait_for(run_in_threadpool(analyse_sync, rec, data, multi, memory), timeout=INFERENCE_TIMEOUT_S)
    except ImageRejected as e:
        raise HTTPException(e.status, str(e))
    except asyncio.TimeoutError:
        raise HTTPException(503, "The model took too long on this image. Try a smaller photo.")


def result_out(rec: FoodRecognizer, a: Analysis, photo_id: str | None, hour: int | None, t0: float) -> dict:
    top_ids = [rec.ids[i] for i in a.order]
    return {
        "photo_id": photo_id,
        "candidates": [{"food": public_food(by_id()[rec.ids[i]]), "confidence": round(float(a.probs[i]), 4),
                        "zero_shot": round(float(a.zero_shot[i]), 4)} for i in a.order],
        "decision": a.decision,  # confident | uncertain | not_food
        "not_food": a.decision == "not_food",
        "food_score": round(a.food_score, 3),
        "confidence": round(a.confidence, 4),
        "abstain_below": rec.cfg["abstain_below"],
        "calibrated": bool(rec.cfg["calibrated"]) and a.personal_weight == 0,
        # parts of the photo that look like another dish; box = [x0, y0, x1, y1] as fractions of the photo
        "also_detected": [{"food": public_food(by_id()[rec.ids[i]]), "confidence": round(p, 3), "box": list(box)}
                          for i, p, box in a.also_detected if rec.ids[i] not in top_ids[:1]],
        "personalized": a.personal_weight > 0,
        "personal_weight": round(a.personal_weight, 3),
        "suggested_meal_type": meal_type_for_hour(hour if hour is not None else datetime.now().hour),
        "timing_ms": round((time.perf_counter() - t0) * 1000),
        "model_version": rec.cfg["version"],
        "probe_used": a.probe_used,
        "quality_warnings": a.warnings,
    }


@router.post("/recognize")
async def recognize(request: Request, image: UploadFile = File(...), multi: bool = Query(True),
                    hour: int | None = Query(None, ge=0, le=23, description="client local hour, for the meal-type hint"),
                    user: dict = Depends(writer)):
    rec = recognizer()
    s = get_settings()
    # CLIP inference is the heaviest thing this server does: limit it per account and per address
    lim = ratelimit.limiters()
    if not is_demo(user):  # the shared demo account has its own per-visitor cap (demo.writer)
        ratelimit.check(lim.recognize_user, user["_id"], "You've recognised a lot of photos this hour.")
    ratelimit.check(lim.recognize_ip, ratelimit.client_ip(request), "Too many photos from this network this hour.")
    data = await read_upload(request, image)

    db = get_db()
    # few-shot personalisation memory: this user's past corrections only (none for the shared demo)
    mem = [] if is_demo(user) else await db.corrections.find({"user_id": user["_id"]}, {"embedding": 1, "food_id": 1}) \
        .sort("created_at", -1).limit(s.knn_memory_limit).to_list(s.knn_memory_limit)
    index = {fid: i for i, fid in enumerate(rec.ids)}
    mem = [m for m in mem if m["food_id"] in index]
    memory = None
    if mem:
        memory = (np.stack([np.frombuffer(m["embedding"], dtype=np.float32) for m in mem]),
                  np.array([index[m["food_id"]] for m in mem]))

    t0 = time.perf_counter()
    _, a, thumb = await run_model(rec, data, multi, memory)
    now = datetime.now(timezone.utc)
    photo = {"user_id": user["_id"], "top": [rec.ids[i] for i in a.order], "created_at": now,
             "expires_at": now + PHOTO_LIFETIME}
    if not is_demo(user):  # everyone shares the demo login, so a photo stored there would be visible to strangers
        photo |= {"thumb": Binary(thumb), "embedding": Binary(a.embedding.astype(np.float32).tobytes())}
    pid = (await db.photos.insert_one(photo)).inserted_id
    return result_out(rec, a, str(pid), hour, t0)


@router.post("/recognize/guest")
async def recognize_guest(request: Request, image: UploadFile = File(...)):
    """Try recognition without an account (landing page). Nothing is stored; tightly rate-limited."""
    rec = recognizer()
    lim = ratelimit.limiters()
    ratelimit.check(lim.guest_ip, ratelimit.client_ip(request), "You've used your free tries. Sign up to continue.")
    ratelimit.check(lim.guest_total, "guest", "The free try-out is busy right now.")
    data = await read_upload(request, image)
    t0 = time.perf_counter()
    _, a, _ = await run_model(rec, data, False, None)
    return result_out(rec, a, None, None, t0)


@router.get("/photos/{photo_id}")
async def photo(photo_id: str, user: dict = Depends(current_user)):
    p = await get_db().photos.find_one({"_id": oid(photo_id, "photo"), "user_id": user["_id"]}, {"thumb": 1})
    if not p or "thumb" not in p:
        raise HTTPException(404, "No such photo (photos are deleted after 24 hours)")
    return Response(bytes(p["thumb"]), media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


@router.get("/corrections")
async def corrections(user: dict = Depends(current_user)):
    """What the personalisation layer has learned for this user."""
    rows = await get_db().corrections.aggregate([
        {"$match": {"user_id": user["_id"]}},
        {"$group": {"_id": {"food": "$food_id", "predicted": "$predicted"}, "n": {"$sum": 1}}},
        {"$sort": {"n": -1}}, {"$limit": 20},
    ]).to_list(20)
    names = by_id()
    total = await get_db().corrections.count_documents({"user_id": user["_id"]})
    return {"total": total,
            "items": [{"food": names[r["_id"]["food"]]["name"] if r["_id"]["food"] in names else r["_id"]["food"],
                       "was_predicted_as": names.get(r["_id"]["predicted"] or "", {}).get("name"),
                       "count": r["n"]} for r in rows]}


@router.delete("/corrections", status_code=204)
async def forget_corrections(user: dict = Depends(writer)):
    """Delete every stored image embedding used for this user's personalisation."""
    await get_db().corrections.delete_many({"user_id": user["_id"]})
    return Response(status_code=204)
