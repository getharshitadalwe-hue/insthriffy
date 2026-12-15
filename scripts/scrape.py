"""Fetch recent posts from the stores in stores.txt via Apify, tag them, and update data/items.json.

Usage:
  APIFY_TOKEN=... python scripts/scrape.py            # real run
  python scripts/scrape.py --fixture sample.json      # test with saved scraper output
"""
import argparse
import datetime as dt
import io
import json
import os
import re
import sys
import time
from pathlib import Path

import requests
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from tagger import tag  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
IMG = DATA / "img"
ITEMS = DATA / "items.json"
API = "https://api.apify.com/v2"


def load_stores() -> list[str]:
    handles = []
    for line in (ROOT / "stores.txt").read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        m = re.search(r"instagram\.com/([^/?#\s]+)", line)
        handle = (m.group(1) if m else line).lstrip("@").strip("/").lower()
        if handle and handle not in handles:
            handles.append(handle)
    return handles


def run_apify(cfg: dict, handles: list[str]) -> list[dict]:
    token = os.environ.get("APIFY_TOKEN")
    if not token:
        sys.exit("APIFY_TOKEN is not set")
    s = requests.Session()
    s.headers["Authorization"] = f"Bearer {token}"
    body = {
        "usernames": handles,
        "postsPerProfile": cfg["postsPerStore"],
        "newerThan": f"{cfg['lookbackDays']} days",
    }
    r = s.post(f"{API}/acts/{cfg['apifyActor']}/runs", json=body, timeout=60)
    r.raise_for_status()
    run = r.json()["data"]
    print(f"Apify run {run['id']} started")
    deadline = time.time() + 20 * 60
    while run["status"] in ("READY", "RUNNING") and time.time() < deadline:
        r = s.get(f"{API}/actor-runs/{run['id']}", params={"waitForFinish": 60}, timeout=90)
        r.raise_for_status()
        run = r.json()["data"]
    print(f"Apify run finished: {run['status']}")
    if run["status"] != "SUCCEEDED":
        sys.exit(f"Apify run did not succeed: {run['status']}")
    r = s.get(f"{API}/datasets/{run['defaultDatasetId']}/items", params={"clean": "true"}, timeout=120)
    r.raise_for_status()
    return r.json()


def g(d, *path, default=None):
    for p in path:
        if isinstance(d, dict):
            d = d.get(p)
        else:
            return default
    return d if d is not None else default


def to_iso(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return dt.datetime.fromtimestamp(v, dt.timezone.utc).isoformat()
    try:
        return dt.datetime.fromisoformat(str(v).replace("Z", "+00:00")).astimezone(dt.timezone.utc).isoformat()
    except ValueError:
        return None


def normalise(raw: dict) -> dict | None:
    """Map one scraper row (either common output shape) to our item shape."""
    code = raw.get("code") or raw.get("shortCode")
    if not code:
        return None
    caption = raw.get("caption")
    if isinstance(caption, dict):
        caption = caption.get("text")
    caption = caption or ""
    store = (g(raw, "user", "username") or raw.get("ownerUsername") or raw.get("scraped_username") or "").lower()
    kind_raw = raw.get("product_type") or raw.get("productType") or raw.get("type") or ""
    media_type = raw.get("media_type")
    if kind_raw == "clips" or raw.get("isReel"):
        kind = "reel"
    elif kind_raw in ("carousel_container", "Sidecar") or media_type == 8:
        kind = "carousel"
    else:
        kind = "post"
    images = []
    for c in raw.get("carousel_media") or []:
        u = c.get("image_url") or g(c, "image_versions2", "candidates", 0, "url")
        if u:
            images.append(u)
    images += raw.get("images") or []
    main = raw.get("image_url") or raw.get("displayUrl") or g(raw, "image_versions2", "candidates", 0, "url")
    if main:
        images.insert(0, main)
    images = list(dict.fromkeys(images))[:6]
    url = raw.get("post_url") or raw.get("url") or f"https://www.instagram.com/{'reel' if kind == 'reel' else 'p'}/{code}/"
    return {
        "id": code,
        "store": store,
        "url": url,
        "kind": kind,
        "caption": caption[:1500],
        "postedAt": to_iso(raw.get("taken_at") or raw.get("timestamp")),
        "pinned": bool(raw.get("is_pinned")),
        "_images": images,
    }


def save_thumb(code: str, idx: int, url: str) -> str | None:
    name = f"{code}_{idx}.jpg"
    path = IMG / name
    if path.exists():
        return f"img/{name}"
    try:
        r = requests.get(url, timeout=30)
        r.raise_for_status()
        im = Image.open(io.BytesIO(r.content)).convert("RGB")
        im.thumbnail((640, 800))
        im.save(path, "JPEG", quality=72, optimize=True, progressive=True)
        return f"img/{name}"
    except Exception as e:  # expired link, network error, bad image
        print(f"  could not save image for {code}: {e}")
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", help="use saved scraper output instead of calling Apify")
    args = ap.parse_args()

    cfg = json.loads((ROOT / "config.json").read_text())
    handles = load_stores()
    print(f"{len(handles)} stores: {', '.join(handles)}")
    IMG.mkdir(parents=True, exist_ok=True)

    raw_rows = json.loads(Path(args.fixture).read_text()) if args.fixture else run_apify(cfg, handles)
    print(f"{len(raw_rows)} rows from scraper")

    existing = {}
    if ITEMS.exists():
        existing = {i["id"]: i for i in json.loads(ITEMS.read_text()).get("items", [])}

    now = dt.datetime.now(dt.timezone.utc).isoformat()
    new_count = updated = 0
    for raw in raw_rows:
        if raw.get("error") or raw.get("ok") is False:
            continue
        item = normalise(raw)
        if not item or item["store"] not in handles:
            continue
        images = item.pop("_images")
        old = existing.get(item["id"])
        tags = tag(item["caption"])
        if old:
            # caption may have been edited (e.g. "SOLD" added): re-tag, keep first-seen time and saved images
            if old.get("status") != tags["status"]:
                updated += 1
            old.update({**item, **tags, "images": old.get("images") or [], "lastSeen": now})
            if not old["images"]:
                old["images"] = [p for p in (save_thumb(item["id"], i, u) for i, u in enumerate(images[:4])) if p]
            continue
        saved = [p for p in (save_thumb(item["id"], i, u) for i, u in enumerate(images[:4])) if p]
        existing[item["id"]] = {**item, **tags, "images": saved, "firstSeen": now, "lastSeen": now}
        new_count += 1

    # drop stores that were removed and items older than keepDays
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=cfg["keepDays"])
    kept = {}
    for k, i in existing.items():
        when = i.get("postedAt") or i.get("firstSeen")
        if i["store"] in handles and dt.datetime.fromisoformat(when) >= cutoff:
            kept[k] = i
    live_imgs = {p.split("/", 1)[1] for i in kept.values() for p in i.get("images", [])}
    for f in IMG.glob("*.jpg"):
        if f.name not in live_imgs:
            f.unlink()

    items = sorted(kept.values(), key=lambda i: i.get("postedAt") or i["firstSeen"], reverse=True)
    ITEMS.write_text(json.dumps({"updatedAt": now, "stores": handles, "items": items}, ensure_ascii=False, indent=0))
    print(f"{new_count} new, {updated} status changes, {len(items)} items in feed")


if __name__ == "__main__":
    main()
