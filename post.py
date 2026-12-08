"""TAKSAL47 auto-poster. Posts every due entry in schedule.json as a Reel on Instagram and the Facebook Page.
Env: IG_USER_ID, IG_ACCESS_TOKEN (Instagram); FB_PAGE_ID, FB_PAGE_TOKEN (Facebook, optional).
Per entry flags: instagram_posted, facebook_posted (legacy "posted" counts as instagram_posted)."""
import json, os, sys, time, datetime as dt, requests
G = "https://graph.facebook.com/v21.0"
UID, TOK = os.environ.get("IG_USER_ID"), os.environ.get("IG_ACCESS_TOKEN")
PID, PTOK = os.environ.get("FB_PAGE_ID"), os.environ.get("FB_PAGE_TOKEN")
WINDOW_H = 36   # still post if the run was late by up to this many hours

def check(r):
    try: j = r.json()
    except Exception: j = {"raw": r.text}
    if r.status_code >= 400 or "error" in j:
        sys.exit(f"API error {r.status_code}: {json.dumps(j)[:600]}")
    return j

def post_instagram(e):
    path = e["video"]; size = os.path.getsize(path); data = open(path, "rb").read()
    for attempt in range(1, 4):
        j = check(requests.post(f"{G}/{UID}/media", data={
            "media_type": "REELS", "upload_type": "resumable", "caption": e["caption"],
            "share_to_feed": "true", "access_token": TOK}))
        cid, uri = j["id"], j["uri"]
        print("container", cid, "upload uri host:", uri.split("/")[2], "attempt", attempt)
        r = requests.post(uri, data=data, timeout=900, headers={
            "Authorization": f"OAuth {TOK}", "offset": "0", "file_size": str(size),
            "Content-Type": "application/octet-stream"})
        print("upload response:", r.status_code, r.text[:400])
        if r.status_code < 400: break
        time.sleep(15)
    else: sys.exit("Instagram upload failed 3 times")
    for _ in range(60):
        s = check(requests.get(f"{G}/{cid}", params={"fields": "status_code,status", "access_token": TOK}))
        print("instagram status:", s)
        if s.get("status_code") == "FINISHED": break
        if s.get("status_code") == "ERROR": sys.exit("Instagram rejected the video: " + json.dumps(s))
        time.sleep(10)
    else: sys.exit("Timed out waiting for Instagram to process the video")
    return check(requests.post(f"{G}/{UID}/media_publish", data={"creation_id": cid, "access_token": TOK}))["id"]

def post_facebook(e):
    path = e["video"]; size = os.path.getsize(path)
    j = check(requests.post(f"{G}/{PID}/video_reels", data={"upload_phase": "start", "access_token": PTOK}))
    vid, url = j["video_id"], j["upload_url"]
    with open(path, "rb") as f:
        check(requests.post(url, data=f, headers={"Authorization": f"OAuth {PTOK}", "offset": "0", "file_size": str(size)}, timeout=600))
    check(requests.post(f"{G}/{PID}/video_reels", data={
        "upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
        "description": e["caption"], "access_token": PTOK}))
    for _ in range(60):
        s = check(requests.get(f"{G}/{vid}", params={"fields": "status", "access_token": PTOK}))
        print("facebook status:", s)
        st = (s.get("status") or {}).get("video_status")
        if st in ("ready", "published"): break
        if st == "error": sys.exit("Facebook rejected the video: " + json.dumps(s))
        time.sleep(10)
    return vid

def main():
    if "--check" in sys.argv:
        if UID and TOK:
            j = check(requests.get(f"{G}/{UID}", params={"fields": "username", "access_token": TOK}))
            print("INSTAGRAM TOKEN OK for", j.get("username"))
        if PID and PTOK:
            j = check(requests.get(f"{G}/{PID}", params={"fields": "name", "access_token": PTOK}))
            print("FACEBOOK PAGE TOKEN OK for", j.get("name"))
        return
    entries = json.load(open("schedule.json")); now = dt.datetime.now(dt.timezone.utc); changed = False
    for e in entries:
        ig_done = e.get("instagram_posted") or e.get("posted")
        fb_done = e.get("facebook_posted") or not (PID and PTOK)
        if ig_done and fb_done: continue
        when = dt.datetime.fromisoformat(e["when"])
        if now < when: continue
        if now - when > dt.timedelta(hours=WINDOW_H):
            print("skipping, too old:", e["id"]); continue
        if not ig_done and UID and TOK:
            print("posting to Instagram:", e["id"]); e["instagram_media_id"] = post_instagram(e); e["instagram_posted"] = True; changed = True
            json.dump(entries, open("schedule.json", "w"), indent=2, ensure_ascii=False)
        if not fb_done:
            print("posting to Facebook:", e["id"]); e["facebook_video_id"] = post_facebook(e); e["facebook_posted"] = True; changed = True
            json.dump(entries, open("schedule.json", "w"), indent=2, ensure_ascii=False)
    print("done, changed =", changed)
main()
