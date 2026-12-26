from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.errors import PyMongoError

from .config import get_settings
from .db import get_db

bearer = HTTPBearer(auto_error=False)


PASSWORD_MIN_CHARS = 8
PASSWORD_MAX_BYTES = 72  # bcrypt only looks at the first 72 bytes; bcrypt 5 raises ValueError beyond that


def password_problem(password: str) -> str | None:
    """Why this password can't be used, or None. Bytes, not characters: an emoji is 4 bytes."""
    if len(password) < PASSWORD_MIN_CHARS:
        return f"Password must be at least {PASSWORD_MIN_CHARS} characters"
    if len(password.encode("utf-8")) > PASSWORD_MAX_BYTES:
        return (f"Password is too long: the limit is {PASSWORD_MAX_BYTES} bytes "
                "(72 plain letters; emoji and some scripts use 3-4 bytes each)")
    return None


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:  # e.g. a password over 72 bytes: it can't match anything we stored
        return False


def create_token(user: dict) -> str:
    """`tv` is the user's token_version. Raising it in the database revokes every older token."""
    s = get_settings()
    exp = datetime.now(timezone.utc) + timedelta(minutes=s.jwt_expire_minutes)
    return jwt.encode({"sub": str(user["_id"]), "tv": user.get("token_version", 0), "exp": exp},
                      s.jwt_secret, algorithm="HS256")


async def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> dict:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    try:
        payload = jwt.decode(creds.credentials, get_settings().jwt_secret, algorithms=["HS256"])
        uid = ObjectId(payload["sub"])
    except (jwt.PyJWTError, KeyError, TypeError, InvalidId):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired session")
    try:
        user = await get_db().users.find_one({"_id": uid})
    except PyMongoError:
        # the database is down: that is our problem, not a bad session, so don't log the user out
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The database is unavailable. Please try again shortly.")
    # tokens issued before token_version existed have no "tv" and count as version 0
    if not user or payload.get("tv", 0) != user.get("token_version", 0):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired session")
    return user
