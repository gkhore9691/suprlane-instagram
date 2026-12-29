#!/usr/bin/env python3
"""Publish the next unposted entry in queue.json to Instagram (official API).

An entry counts as posted when the account already has a post with the same caption,
so there is no state file. Needs IG_ACCESS_TOKEN and IMAGE_BASE_URL.
Use --dry-run to see what would be posted without publishing anything.
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

# Facebook-login tokens start with "EAA"; Instagram-login tokens use the other host.
FACEBOOK = os.environ.get("IG_ACCESS_TOKEN", "").startswith("EAA")
API = os.environ.get("IG_API_BASE") or f"https://graph.{'facebook' if FACEBOOK else 'instagram'}.com/v27.0"
MIN_GAP_HOURS = 4  # stops a re-run from posting twice in a row
ROOT = Path(__file__).resolve().parent


def call(url, params=None, post=False):
    headers = {"Authorization": "Bearer " + os.environ["IG_ACCESS_TOKEN"]}
    data = None
    if params and post:
        data = urllib.parse.urlencode(params).encode()
    elif params:
        url += "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"Instagram API error {e.code}: {e.read().decode(errors='replace')}")


def account_id():
    if not FACEBOOK:
        return call(API + "/me", {"fields": "user_id"})["user_id"]
    pages = call(API + "/me/accounts", {"fields": "instagram_business_account"}).get("data", [])
    ids = [p["instagram_business_account"]["id"] for p in pages if "instagram_business_account" in p]
    if len(ids) != 1:
        sys.exit(f"Expected one Facebook Page linked to Instagram, found {len(ids)}.")
    return ids[0]


def published(user):
    """All posts already on the account, newest first."""
    out, page = [], call(f"{API}/{user}/media", {"fields": "caption,timestamp", "limit": 50})
    while True:
        out += page.get("data", [])
        nxt = page.get("paging", {}).get("next")
        if not nxt:
            return out
        page = call(nxt)


def wait_ready(container):
    for _ in range(30):
        status = call(f"{API}/{container}", {"fields": "status_code"}).get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            sys.exit(f"Instagram could not process the image (status {status}).")
        time.sleep(10)
    sys.exit("Timed out waiting for Instagram to process the image.")


def create(user, **params):
    container = call(f"{API}/{user}/media", params, post=True)["id"]
    wait_ready(container)
    return container


def main():
    queue = json.loads((ROOT / "queue.json").read_text(encoding="utf-8"))
    for item in queue:
        missing = [n for n in item["images"] if not (ROOT / "images" / n).is_file()]
        if missing or not 1 <= len(item["images"]) <= 10:
            sys.exit(f"{item['id']}: fix its images list ({missing or 'needs 1 to 10'}).")
    dry = "--dry-run" in sys.argv
    if not os.environ.get("IG_ACCESS_TOKEN"):
        if not dry:
            sys.exit("IG_ACCESS_TOKEN is not set.")
        print("No token, so not checking Instagram. Queue:", ", ".join(i["id"] for i in queue))
        return
    user = account_id()
    done = published(user)
    captions = {(m.get("caption") or "").strip() for m in done}
    item = next((i for i in queue if i["caption"].strip() not in captions), None)
    if item is None:
        print("Nothing left to post. Add entries to queue.json.")
        return
    if done:
        last = max(datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z") for m in done)
        if (datetime.now(timezone.utc) - last).total_seconds() < MIN_GAP_HOURS * 3600:
            print(f"Last post was under {MIN_GAP_HOURS} hours ago. Skipping.")
            return
    if dry:
        print(f"Would post {item['id']}:\n{item['caption']}")
        return
    base = os.environ["IMAGE_BASE_URL"].rstrip("/")
    urls = [f"{base}/{n}" for n in item["images"]]
    if len(urls) == 1:
        container = create(user, image_url=urls[0], caption=item["caption"])
    else:
        children = [create(user, image_url=u, is_carousel_item="true") for u in urls]
        container = create(user, media_type="CAROUSEL", children=",".join(children), caption=item["caption"])
    result = call(f"{API}/{user}/media_publish", {"creation_id": container}, post=True)
    print(f"Posted {item['id']} (media id {result['id']}).")


if __name__ == "__main__":
    main()
