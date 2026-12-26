"""Account management (A10): change password, log out everywhere, export, delete.

Password reset by email is not implemented: it needs an email provider."""
import csv
import io
import json
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, field_validator
from pymongo import ReturnDocument

from .auth import check_new_password
from .db import get_db
from .demo import not_demo
from .security import create_token, current_user, hash_password, verify_password
from .services.nutrition import NUTRIENTS

router = APIRouter(prefix="/api/auth", tags=["account"])
# every collection that holds data belonging to a user (keyed by user_id)
USER_COLLECTIONS = ("meals", "photos", "corrections", "custom_foods")


class ChangePasswordIn(BaseModel):
    current_password: str = Field(max_length=512)
    new_password: str

    _pw = field_validator("new_password")(check_new_password)


class DeleteIn(BaseModel):
    password: str = Field(max_length=512)
    confirm: Literal["DELETE"]


def require_password(user: dict, password: str) -> None:
    # 400, not 401: the session is fine, and the frontend signs out on 401
    if not verify_password(password, user["password_hash"]):
        raise HTTPException(400, "That password isn't right")


@router.post("/change-password")
async def change_password(body: ChangePasswordIn, user: dict = Depends(not_demo)):
    """Revokes every existing session and returns a new token, so this device stays signed in."""
    require_password(user, body.current_password)
    updated = await get_db().users.find_one_and_update(
        {"_id": user["_id"]},
        {"$set": {"password_hash": hash_password(body.new_password)}, "$inc": {"token_version": 1}},
        return_document=ReturnDocument.AFTER)
    return {"token": create_token(updated)}


@router.post("/logout-all", status_code=204)
async def logout_all(user: dict = Depends(not_demo)):
    await get_db().users.update_one({"_id": user["_id"]}, {"$inc": {"token_version": 1}})
    return Response(status_code=204)


@router.delete("/me", status_code=204)
async def delete_account(body: DeleteIn, user: dict = Depends(not_demo)):
    """Delete the user and everything stored about them: meals, photo thumbnails and embeddings,
    and personalisation embeddings. The profile is part of the user document."""
    require_password(user, body.password)
    db = get_db()
    # revoke sessions first: if a later step fails, the account can still be deleted by signing in again
    await db.users.update_one({"_id": user["_id"]}, {"$inc": {"token_version": 1}})
    for coll in USER_COLLECTIONS:
        await db[coll].delete_many({"user_id": user["_id"]})
    await db.users.delete_one({"_id": user["_id"]})
    return Response(status_code=204)


def csv_safe(value):
    """Stop spreadsheet apps from running a text cell as a formula."""
    return "'" + value if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


MEAL_FIELDS = ("date", "meal_type", "food_id", "food_name", "serving_label", "quantity", "size", "grams")


@router.get("/export")
async def export(format: Literal["json", "csv"] = Query("json"), user: dict = Depends(current_user)):
    """JSON: account, profile, meals and corrections. CSV: the meals table."""
    db = get_db()
    meals = [{**{k: m.get(k) for k in MEAL_FIELDS}, **{k: m["nutrients"].get(k) for k in NUTRIENTS},
              "logged_at": m["created_at"].isoformat()}
             async for m in db.meals.find({"user_id": user["_id"]}).sort([("date", 1), ("created_at", 1)])]
    if format == "csv":
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=[*MEAL_FIELDS, *NUTRIENTS, "logged_at"])
        w.writeheader()
        w.writerows({k: csv_safe(v) for k, v in m.items()} for m in meals)
        body, media = buf.getvalue(), "text/csv; charset=utf-8"
    else:
        corrections = [{"food_id": c["food_id"], "predicted": c.get("predicted"), "created_at": c["created_at"].isoformat()}
                       async for c in db.corrections.find({"user_id": user["_id"]}, {"embedding": 0})]
        custom = [{k: v for k, v in d.items() if k not in ("_id", "user_id", "created_at")}
                  async for d in db.custom_foods.find({"user_id": user["_id"]})]
        body = json.dumps({
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "account": {"name": user["name"], "email": user["email"], "created_at": user["created_at"].isoformat()},
            "profile": user.get("profile"), "meals": meals,
            "corrections": corrections, "custom_foods": custom,
            "note": "Each correction also has a 512-number image embedding, which is left out here.",
        }, ensure_ascii=False, indent=1)
        media = "application/json"
    return Response(body, media_type=media,
                    headers={"Content-Disposition": f'attachment; filename="nutrisnap-export.{format}"',
                             "Cache-Control": "no-store"})
