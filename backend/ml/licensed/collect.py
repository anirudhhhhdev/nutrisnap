"""Collect openly licensed photos from Wikimedia Commons and record who made them.

    python -m ml.licensed.collect list     # choose photos -> manifest.json (commit this)
    python -m ml.licensed.collect fetch    # download the listed photos -> images/ (git-ignored)

Only CC0, public domain, CC BY and CC BY-SA photos are used. Choice is random with a fixed seed, at
most 4 photos per photographer and class. Splits are made per photographer (hash of the name), so
near-identical shots by one person never end up in both train and test. Photos rejected by eye are
listed in rejected.json with a reason.
"""
from __future__ import annotations

import hashlib
import html
import json
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PARTIAL = HERE / "manifest.partial.json"  # list in progress, not in git
MANIFEST, REJECTED, IMAGES = HERE / "manifest.json", HERE / "rejected.json", HERE / "images"
UA = "food-photo-research/1.0 python-urllib"
OK_LICENCE = re.compile(r"^(CC0|Public domain|PDM|CC BY(-SA)? \d)", re.I)
PER_AUTHOR = 4


def get(url: str, tries: int = 14) -> bytes | None:
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=40) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                return None
            asked = e.headers.get("Retry-After") or ""
            if asked.isdigit() and int(asked) > 120:  # this address is refused for good, e.g. an unusual size
                return None
            # wait as long as the server asks (plus a little more each time); 6 s, 12 s ... if it doesn't say
            time.sleep(min(90, int(asked) + k + 1 if asked.isdigit() else 6 * (k + 1)))
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(4 * (k + 1))
    return None


def category_files(cat: str) -> list[dict]:
    out, cont = [], {}
    for _ in range(3):  # up to 150 files are enough to choose from
        p = {"action": "query", "format": "json", "formatversion": 2, "generator": "categorymembers", "gcmtype": "file",
             "gcmtitle": f"Category:{cat}", "gcmlimit": 50, "prop": "imageinfo", "iiprop": "url|mime|size|extmetadata",
             "iiurlwidth": 500, "iiextmetadatafilter": "LicenseShortName|Artist", **cont}
        raw = get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(p))
        if raw is None:
            print("  failed:", cat, flush=True)
            break
        d = json.loads(raw)
        out += [pg for pg in d.get("query", {}).get("pages", []) if pg.get("imageinfo")]
        cont = d.get("continue") or {}
        time.sleep(1.0)
        if not cont:
            break
    return out


def split_of(author: str) -> str:
    h = int(hashlib.sha256(author.encode()).hexdigest(), 16) % 100
    return "train" if h < 45 else "val" if h < 65 else "test"


def choose() -> None:
    spec = json.loads((HERE / "classes.json").read_text())
    used = {i["title"] for i in json.loads((HERE.parent / "testset" / "manifest.json").read_text())["items"]}
    # saved after every class, so an interrupted run continues where it stopped
    saved = PARTIAL if PARTIAL.exists() else MANIFEST
    items = json.loads(saved.read_text())["items"] if saved.exists() else []
    used |= {i["title"] for i in items}
    done = {i["label"] for i in items}
    for label, c in spec["classes"].items():
        if label in done:
            continue
        rng = random.Random(f"42-{label}")
        limit = c.get("limit", spec["per_class"])
        picked: list[dict] = []
        per_author: dict[str, int] = {}
        for cat in c["categories"]:
            files = category_files(cat)
            rng.shuffle(files)
            here = 0
            for f in files:
                if len(picked) >= limit or here >= c.get("per_category", limit):
                    break
                ii = f["imageinfo"][0]
                meta = ii.get("extmetadata") or {}  # an empty one comes back as []
                lic = meta.get("LicenseShortName", {}).get("value", "")
                artist = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", ""))
                author = html.unescape(artist).strip()[:80] or "unknown"
                if f["title"] in used or ii["mime"] != "image/jpeg" or min(ii["width"], ii["height"]) < 300:
                    continue
                if not OK_LICENCE.match(lic):
                    continue
                if per_author.get(author, 0) >= PER_AUTHOR:
                    continue
                per_author[author] = per_author.get(author, 0) + 1
                used.add(f["title"])
                here += 1
                picked.append({"file": f"{label}/{f['pageid']}.jpg", "label": label, "split": split_of(author),
                               "category": cat, "title": f["title"], "page": ii["descriptionurl"],
                               "url": ii["thumburl"].split("?")[0], "license": lic, "author": author})
        print(f"{label}: {len(picked)}", flush=True)
        items += picked
        source = "Wikimedia Commons, ~500 px thumbnails; licence and author per photo"
        PARTIAL.write_text(json.dumps({"source": source, "items": items}, indent=0, ensure_ascii=False))
    if PARTIAL.exists():
        PARTIAL.replace(MANIFEST)
    print(len(items), "photos listed")


def fetch() -> int:
    missing = 0
    items = json.loads((PARTIAL if PARTIAL.exists() else MANIFEST).read_text())["items"]
    for n, it in enumerate(items):
        dest = IMAGES / it["file"]
        if dest.exists():
            continue
        data = get(it["url"])
        if data is None:
            missing += 1
            print("missing", it["file"], flush=True)
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        if n % 100 == 0:
            print(n, "/", len(items), flush=True)
        time.sleep(0.4)
    print("done, missing", missing)
    return 1 if missing else 0


if __name__ == "__main__":
    {"list": choose, "fetch": fetch}[sys.argv[1]]()
