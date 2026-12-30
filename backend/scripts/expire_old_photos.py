"""Give photos saved by older versions of the app an expiry time.

    python -m scripts.expire_old_photos            # only counts, changes nothing
    python -m scripts.expire_old_photos --apply    # sets the expiry

Photos of logged meals used to be kept forever. New ones expire after 24 hours, but old documents have no
`expires_at`, so MongoDB's expiry index never removes them. With --apply they are deleted 24 hours from
now. Meals and their numbers stay; only the thumbnail and its embedding go. This can't be undone.
"""
from __future__ import annotations

import argparse
from datetime import UTC, datetime

import pymongo

from app.config import get_settings
from app.recognize import PHOTO_LIFETIME

OLD = {"expires_at": None}  # missing or null


def run(db, apply: bool) -> int:
    n = db.photos.count_documents(OLD)
    if apply and n:
        when = datetime.now(UTC) + PHOTO_LIFETIME
        ids = [p["_id"] for p in db.photos.find(OLD, {"_id": 1})]
        db.photos.update_many({"_id": {"$in": ids}}, {"$set": {"expires_at": when}})
        # the diary shows the thumbnail until this time
        db.meals.update_many({"photo_id": {"$in": ids}}, {"$set": {"photo_expires_at": when}})
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    apply = ap.parse_args().apply
    s = get_settings()
    n = run(pymongo.MongoClient(s.mongo_uri)[s.mongo_db], apply)
    print(f"{n} photos without an expiry in '{s.mongo_db}'" +
          (": they will be deleted in 24 hours" if apply else " (nothing changed; add --apply to expire them)"))


if __name__ == "__main__":
    main()
