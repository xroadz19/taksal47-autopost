"""TAKSAL47 Instagram auto-poster. Posts every due, unposted entry in schedule.json as a Reel.
Env: IG_USER_ID, IG_ACCESS_TOKEN. Uses Instagram's resumable upload, so no public video URL is needed."""
import json, os, sys, time, datetime as dt, requests
G = "https://graph.facebook.com/v21.0"
UID, TOK = os.environ["IG_USER_ID"], os.environ["IG_ACCESS_TOKEN"]
WINDOW_H = 36   # still post if the run was late by up to this many hours

def check(r):
    try: j = r.json()
    except Exception: j = {"raw": r.text}
    if r.status_code >= 400 or "error" in j:
        sys.exit(f"API error {r.status_code}: {json.dumps(j)[:600]}")
    return j

def post(e):
    path = e["video"]; size = os.path.getsize(path)
    j = check(requests.post(f"{G}/{UID}/media", data={
        "media_type": "REELS", "upload_type": "resumable", "caption": e["caption"],
        "share_to_feed": "true", "access_token": TOK}))
    cid, uri = j["id"], j["uri"]
    with open(path, "rb") as f:
        check(requests.post(uri, data=f, headers={"Authorization": f"OAuth {TOK}", "offset": "0", "file_size": str(size)}, timeout=600))
    for _ in range(60):
        s = check(requests.get(f"{G}/{cid}", params={"fields": "status_code,status", "access_token": TOK}))
        print("status:", s)
        if s.get("status_code") == "FINISHED": break
        if s.get("status_code") == "ERROR": sys.exit("Instagram rejected the video: " + json.dumps(s))
        time.sleep(10)
    else: sys.exit("Timed out waiting for Instagram to process the video")
    return check(requests.post(f"{G}/{UID}/media_publish", data={"creation_id": cid, "access_token": TOK}))["id"]

def main():
    if "--check" in sys.argv:
        j = check(requests.get(f"{G}/{UID}", params={"fields": "username", "access_token": TOK}))
        print("TOKEN OK for", j.get("username")); return
    entries = json.load(open("schedule.json")); now = dt.datetime.now(dt.timezone.utc); changed = False
    for e in entries:
        if e.get("posted"): continue
        when = dt.datetime.fromisoformat(e["when"])
        if now < when: continue
        if now - when > dt.timedelta(hours=WINDOW_H):
            print("skipping, too old:", e["id"]); continue
        print("posting", e["id"]); e["instagram_media_id"] = post(e); e["posted"] = True; changed = True
    if changed: json.dump(entries, open("schedule.json", "w"), indent=2, ensure_ascii=False)
    print("done, changed =", changed)
main()
