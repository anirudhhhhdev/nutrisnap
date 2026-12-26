from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field, field_validator
from pymongo.errors import DuplicateKeyError

from . import demo, ratelimit
from .db import get_db
from .security import create_token, current_user, hash_password, password_problem, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


def check_new_password(v: str) -> str:
    if problem := password_problem(v):
        raise ValueError(problem)
    return v


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    email: EmailStr
    password: str

    _pw = field_validator("password")(check_new_password)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=512)  # no length rules here: a wrong password is just a 401


def public_user(u: dict) -> dict:
    return {"id": str(u["_id"]), "name": u["name"], "email": u["email"], "has_profile": bool(u.get("profile"))}


@router.post("/register", status_code=201)
async def register(body: RegisterIn, request: Request):
    ratelimit.check(ratelimit.limiters().register_ip, ratelimit.client_ip(request), "Too many sign-ups from this network.")
    doc = {
        "name": body.name.strip(),
        "email": body.email.lower(),
        "password_hash": hash_password(body.password),
        "created_at": datetime.now(timezone.utc),
    }
    try:
        res = await get_db().users.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(409, "An account with this email already exists")
    doc["_id"] = res.inserted_id
    return {"token": create_token(doc), "user": public_user(doc)}


@router.post("/login")
async def login(body: LoginIn, request: Request, background: BackgroundTasks):
    """Three limits (docs/HOW_IT_WORKS.md, "Login protection"):
    1. per (IP, email): 5 failures in 5 minutes -> 429 for that pair only;
    2. per IP, any email: 30 failures in 15 minutes (one machine trying many accounts);
    3. per email, any IP: after 5 failures each attempt waits 1, 2, 4 ... 30 s. A growing delay,
       never a long lock, so a stranger can't lock the real owner out.
    """
    lim = ratelimit.limiters()
    email = body.email.lower()
    ip = ratelimit.client_ip(request)
    for retry in (lim.login_ip_email.retry_after((ip, email)), lim.login_ip.retry_after(ip),
                  lim.email_backoff.retry_after(email)):
        if retry is not None:
            raise ratelimit.too_many(retry, "Too many failed attempts.")
    u = await get_db().users.find_one({"email": email})
    if not u or not verify_password(body.password, u["password_hash"]):
        lim.login_ip_email.hit((ip, email))
        lim.login_ip.hit(ip)
        lim.email_backoff.fail(email)
        raise HTTPException(401, "Incorrect email or password")
    lim.login_ip_email.reset((ip, email))
    lim.email_backoff.reset(email)
    if demo.is_demo(u):
        background.add_task(demo.refresh_if_stale, u)
    return {"token": create_token(u), "user": public_user(u)}


@router.get("/me")
async def me(background: BackgroundTasks, user: dict = Depends(current_user)):
    if demo.is_demo(user):  # a visitor returning with a saved session
        background.add_task(demo.refresh_if_stale, user)
    return public_user(user)
