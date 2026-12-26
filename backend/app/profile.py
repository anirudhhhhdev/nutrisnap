from fastapi import APIRouter, Depends, HTTPException

from .db import get_db
from .demo import writer
from .schemas import ProfileIn
from .security import current_user
from .services.nutrition import ACTIVITY, eligibility, targets

router = APIRouter(prefix="/api/profile", tags=["profile"])

REFUSALS = {
    "under_18": "Calorie targets aren't offered to anyone under 18. You can still log meals; "
                "for advice on how much to eat, talk to a parent or a doctor.",
    "low_bmi": "A weight-loss goal isn't offered when BMI is under 18.5. You can choose Maintain or Gain, "
               "or just log meals.",
}


def clean(body: ProfileIn) -> dict:
    p = body.model_dump()
    return p if p["targets_enabled"] else {"targets_enabled": False}


def profile_out(profile: dict | None) -> dict:
    return {
        "profile": profile,
        "targets": targets(profile) if profile else None,
        "eligibility": eligibility(profile) if profile else None,
        "activity_levels": [{"id": k, "factor": v[0], "label": v[1]} for k, v in ACTIVITY.items()],
    }


@router.get("")
async def get_profile(user: dict = Depends(current_user)):
    return profile_out(user.get("profile"))


@router.put("")
async def put_profile(body: ProfileIn, user: dict = Depends(writer)):
    p = clean(body)
    e = eligibility(p)
    if p["targets_enabled"] and p["goal"] not in e["allowed_goals"]:
        reason = next((REFUSALS[n] for n in e["notices"] if n in REFUSALS), "That goal isn't available.")
        raise HTTPException(422, reason)
    await get_db().users.update_one({"_id": user["_id"]}, {"$set": {"profile": p}})
    return profile_out(p)


@router.post("/estimate")
async def estimate(body: ProfileIn, _: dict = Depends(current_user)):
    """Preview targets without saving (the form updates live). Never refuses: it reports eligibility."""
    p = clean(body)
    return {"targets": targets(p), "eligibility": eligibility(p)}
