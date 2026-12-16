#!/usr/bin/env python3
"""Refresh the demo spin data: demo/boxes.json plus watch and box thumbnails.

Reads the public Thrillbox API (the same box pages and sound set the app reads),
so odds, values, tiers, box clips and sounds are the server's.
Needs `cwebp` and `ffmpeg` (brew install webp ffmpeg).
Run from the repo root:  python3 tools/build-demo.py
"""
import json, os, subprocess, sys, tempfile, urllib.request
from datetime import datetime, timezone

API = "https://api.thrillbox.com/mystery-boxes/"
SLUGS = ["heritage-box", "thrill-box", "emerald-box"]
OUT = "demo"
WATCH_PX = 240   # reel cards draw at ~112 css px
BOX_PX = 200
SOUNDS = ["open_confirmed", "box_windup_loop", "box_windup_out", "box_lid_open", "reel_launch",
          "reel_tick", "reel_tick_heavy", "reveal_land", "reveal_confetti", "reveal_countup",
          "swipe_commit"] + [f"reveal_land_{t}" for t in
                             ("common", "uncommon", "rare", "epic", "legendary", "mythic")]
UA = {"User-Agent": "Mozilla/5.0 (watchking-thrillbox demo build)"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read()


def thumb(url, dest, px):
    if os.path.exists(dest):
        return
    with tempfile.NamedTemporaryFile(suffix=os.path.splitext(url)[1] or ".img") as src:
        src.write(get(url))
        src.flush()
        subprocess.run(["cwebp", "-quiet", "-q", "72", "-alpha_q", "80", "-m", "6",
                        "-resize", str(px), "0", src.name, "-o", dest], check=True)


def main():
    os.makedirs(f"{OUT}/w", exist_ok=True)
    os.makedirs(f"{OUT}/box", exist_ok=True)
    boxes, keep = [], set()
    for slug in SLUGS:
        d = json.loads(get(API + slug))
        items = []
        for p in d["products"]:
            if p.get("rewardKind") != "WATCH" or not p.get("imageUrl"):
                continue
            pid = p["id"]
            # Named after the image file: a replaced photo gets a new name, so a refresh never keeps a stale one.
            full = p["imageUrl"].rsplit("/", 1)[1]
            keep.add(full)
            thumb(p["imageUrl"], f"{OUT}/w/{full}", WATCH_PX)
            items.append([pid, p.get("brand") or "", p["title"], float(p["price"]),
                          float(p["dropRate"]), p.get("itemTier") or "COMMON", full])
        thumb(d["closedImgUrl"], f"{OUT}/box/{slug}.webp", BOX_PX)
        # Every row the box draws, misses and credits included, as the app's demo mix measures against.
        odds_total = sum(float(p.get("dropRate") or 0) for p in d["products"])
        boxes.append({"slug": slug, "title": d["title"], "price": float(d["price"]), "oddsTotal": odds_total,
                      "hue": d.get("backgroundColor") or "#0E5C4A",
                      "closed": d.get("closedImgUrl"), "opened": d.get("openedImgUrl"),
                      "video": d.get("openedVideoUrl"), "items": items})
        print(f"{slug}: {len(items)} watches", file=sys.stderr)
    for f in os.listdir(f"{OUT}/w"):
        if f not in keep:
            os.remove(f"{OUT}/w/{f}")
    # The app plays the producer's uploads; the bucket sends no CORS headers, so they are copied here.
    os.makedirs(f"{OUT}/snd", exist_ok=True)
    sounds = {}
    for s in json.loads(get("https://api.thrillbox.com/sounds"))["data"]:
        if s["key"] not in SOUNDS or not s.get("isEnabled", True):
            continue
        dest = f"{OUT}/snd/{s['key']}.mp3"
        with tempfile.NamedTemporaryFile(suffix=".wav") as src:
            src.write(get(s["url"]))
            src.flush()
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src.name, "-b:a", "128k", dest], check=True)
        sounds[s["key"]] = {"f": f"snd/{s['key']}.mp3", "v": s.get("volume", 1)}
    for f in os.listdir(f"{OUT}/snd"):
        if f[:-4] not in sounds:
            os.remove(f"{OUT}/snd/{f}")
    data = {"updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "media": "https://thrillbox-prd-media.s3.us-east-1.amazonaws.com/products/",
            "boxes": boxes, "sounds": sounds}
    with open(f"{OUT}/boxes.json", "w") as f:
        json.dump(data, f, separators=(",", ":"), ensure_ascii=False)


if __name__ == "__main__":
    main()
