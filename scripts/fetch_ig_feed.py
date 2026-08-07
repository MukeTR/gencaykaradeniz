#!/usr/bin/env python3
"""Instagram (@gencaykuafor) profilinden son gönderileri scrape.do üzerinden çekip
site galerisine (assets/img/ig-1.jpg .. ig-6.jpg) indirir. Alt metinleri caption'dan üretir.
"""
import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_FILE = os.path.join(ROOT, ".env")
IMG_DIR = os.path.join(ROOT, "assets", "img")
INDEX_HTML = os.path.join(ROOT, "index.html")
USERNAME = "gencaykuafor"
COUNT = 6

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def load_token():
    with open(ENV_FILE) as f:
        for line in f:
            if line.startswith("SCRAPEDO_TOKEN="):
                return line.strip().split("=", 1)[1]
    raise RuntimeError("SCRAPEDO_TOKEN not found in .env")


def scrapedo_get(target_url, extra_headers=None):
    params = {"token": TOKEN, "url": target_url, "customHeaders": "true"}
    qs = urllib.parse.urlencode(params)
    req = urllib.request.Request("https://api.scrape.do/?" + qs)
    headers = {"user-agent": UA}
    if extra_headers:
        headers.update(extra_headers)
    for k, v in headers.items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def fetch_profile_json():
    target = f"https://i.instagram.com/api/v1/users/web_profile_info/?username={USERNAME}"
    raw = scrapedo_get(target, {
        "x-ig-app-id": "936619743392459",
        "x-requested-with": "XMLHttpRequest",
    })
    return json.loads(raw)


def download_image(url, dest_path):
    req = urllib.request.Request(url, headers={"user-agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
    except Exception:
        # fallback: proxy through scrape.do if IG CDN blocks direct
        data = scrapedo_get(url)
    with open(dest_path, "wb") as f:
        f.write(data)


def crop_square_and_resize(path):
    out = subprocess.check_output(["sips", "-g", "pixelWidth", "-g", "pixelHeight", path]).decode()
    w = int([l for l in out.splitlines() if "pixelWidth" in l][0].split(":")[1].strip())
    h = int([l for l in out.splitlines() if "pixelHeight" in l][0].split(":")[1].strip())
    side = min(w, h)
    subprocess.run(["sips", "-c", str(side), str(side), path],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    subprocess.run(["sips", "-Z", "1024", "-s", "formatOptions", "82", path],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)


def main():
    global TOKEN
    TOKEN = load_token()
    data = fetch_profile_json()
    all_edges = data["data"]["user"]["edge_owner_to_timeline_media"]["edges"]
    # video thumbnails often come back low-res/letterboxed; prefer photo posts
    photo_edges = [e for e in all_edges if not e["node"].get("is_video")]
    edges = photo_edges[:COUNT]
    if not edges:
        print("No photo posts found", file=sys.stderr)
        sys.exit(1)
    if len(edges) < COUNT:
        print(f"Only {len(edges)} photo posts available (of {COUNT}) — "
              f"remaining gallery slots left untouched", file=sys.stderr)

    alts = []
    for i, e in enumerate(edges, start=1):
        n = e["node"]
        url = n["display_url"]
        dest = os.path.join(IMG_DIR, f"ig-{i}.jpg")
        download_image(url, dest)
        crop_square_and_resize(dest)
        cap_edges = n.get("edge_media_to_caption", {}).get("edges", [])
        caption = cap_edges[0]["node"]["text"] if cap_edges else ""
        alt = caption.split("\n")[0][:90].strip() or f"Instagram gönderisi {i}"
        alts.append(alt)
        print(f"ig-{i}.jpg <- {n['shortcode']} : {alt}")

    # update alt text in index.html
    with open(INDEX_HTML, encoding="utf-8") as f:
        html = f.read()
    import re
    for i, alt in enumerate(alts, start=1):
        safe_alt = alt.replace('"', "'")
        pattern = re.compile(rf'(src="assets/img/ig-{i}\.jpg" alt=")[^"]*(")')
        html = pattern.sub(lambda m: m.group(1) + safe_alt + m.group(2), html)
    with open(INDEX_HTML, "w", encoding="utf-8") as f:
        f.write(html)
    print("index.html alt texts updated")


if __name__ == "__main__":
    main()
