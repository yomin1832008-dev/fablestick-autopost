"""Fablestick autopost.

Looks in queue/<post>/ for a video.mp4 and post.json. A post goes out only
when post.json has "approved": true (and post_after has passed). Progress is
recorded in status.json; when every platform is done the folder moves to
posted/<post>/ and the video file is deleted to keep the repo small. Run by GitHub Actions (.github/workflows/post.yml).

Secrets (GitHub repo > Settings > Secrets and variables > Actions):
  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN   YouTube
  IG_ACCESS_TOKEN                                     Instagram (Unified login token)
  IG_USER_ID                                          optional, found automatically if empty
"""
import datetime as dt
import json
import os
import shutil
import tempfile
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
QUEUE = ROOT / "queue"
MAX_TRIES = 3
POSTED = ROOT / "posted"
GRAPH = "https://graph.facebook.com/" + os.environ.get("GRAPH_VERSION", "v26.0")
REPO = os.environ.get("GITHUB_REPOSITORY", "")
SHA = os.environ.get("GITHUB_SHA", "main")


def redact(text):
    """Remove secrets and anything token-like from text before it is logged or saved."""
    import re
    text = str(text)
    for name in ("IG_ACCESS_TOKEN", "YT_REFRESH_TOKEN", "YT_CLIENT_SECRET"):
        value = os.environ.get(name, "")
        if len(value) > 8:
            text = text.replace(value, "[redacted]")
    return re.sub(r"[A-Za-z0-9_\-]{40,}", "[redacted]", text)


def log(msg):
    print(redact(msg), flush=True)


def now_utc():
    return dt.datetime.now(dt.timezone.utc)


def parse_time(value):
    if not value:
        return None
    t = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if t.tzinfo is None:  # no zone given: treat as Pakistan time
        t = t.replace(tzinfo=dt.timezone(dt.timedelta(hours=5)))
    return t


def load_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def save_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ---------------- YouTube ----------------
def youtube_client():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=["https://www.googleapis.com/auth/youtube.upload",
                "https://www.googleapis.com/auth/youtube.readonly"],
    )
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def post_youtube(folder, cfg):
    from googleapiclient.http import MediaFileUpload

    yt = cfg.get("youtube", {})
    status = {
        "privacyStatus": yt.get("privacy", "public"),
        "selfDeclaredMadeForKids": False,
        "containsSyntheticMedia": yt.get("ai_generated", True),
    }
    publish_at = parse_time(yt.get("publish_at"))
    if publish_at:
        status["privacyStatus"] = "private"
        status["publishAt"] = publish_at.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    body = {
        "snippet": {
            "title": yt["title"][:100],
            "description": yt.get("description", ""),
            "tags": yt.get("tags", []),
            "categoryId": str(yt.get("category_id", "24")),
        },
        "status": status,
    }
    client = youtube_client()
    media = MediaFileUpload(str(video_file(folder)), mimetype="video/mp4",
                            chunksize=8 * 1024 * 1024, resumable=True)
    req = client.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    video_id = resp["id"]
    log(f"YouTube uploaded: https://youtu.be/{video_id}")
    cover = folder / "cover.jpg"
    if cover.exists():
        try:
            client.thumbnails().set(videoId=video_id,
                                    media_body=MediaFileUpload(str(cover), mimetype="image/jpeg")).execute()
            log("YouTube thumbnail set")
        except Exception as e:  # thumbnail is not worth failing the post
            log(f"YouTube thumbnail skipped: {e}")
    return {"link": f"https://youtu.be/{video_id}", "id": video_id}


# ---------------- Instagram ----------------
def ig_headers():
    return {"Authorization": "Bearer " + os.environ["IG_ACCESS_TOKEN"]}


def graph(method, path, **params):
    r = requests.request(method, f"{GRAPH}/{path}", headers=ig_headers(), data=params if method == "POST" else None,
                         params=params if method == "GET" else None, timeout=60)
    data = r.json()
    if r.status_code >= 400 or "error" in data:
        raise RuntimeError(f"Instagram API error on {path}: {data.get('error', data)}")
    return data


def ig_user_id():
    uid = os.environ.get("IG_USER_ID", "").strip()
    if uid:
        return uid
    data = graph("GET", "me/assigned_instagram_accounts", fields="id,username")
    accounts = data.get("data", [])
    if not accounts:
        raise RuntimeError("No Instagram account is assigned to this token. Set the IG_USER_ID secret.")
    log(f"Instagram account found: @{accounts[0].get('username', '?')}")
    return accounts[0]["id"]


def raw_url(path):
    rel = path.relative_to(ROOT).as_posix()
    return f"https://raw.githubusercontent.com/{REPO}/{SHA}/{rel}"


def post_instagram(folder, cfg):
    ig = cfg.get("instagram", {})
    uid = ig_user_id()
    params = {
        "media_type": "REELS",
        "video_url": raw_url(folder / "video.mp4"),
        "caption": ig.get("caption", ""),
        "share_to_feed": "true",
    }
    if (folder / "cover.jpg").exists():
        params["cover_url"] = raw_url(folder / "cover.jpg")
    container = graph("POST", f"{uid}/media", **params)["id"]
    log(f"Instagram container created: {container}")
    for _ in range(60):  # up to 10 minutes
        time.sleep(10)
        st = graph("GET", container, fields="status_code,status").get("status_code")
        if st == "FINISHED":
            break
        if st in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram processing failed: {st}")
    else:
        raise RuntimeError("Instagram processing timed out")
    media_id = graph("POST", f"{uid}/media_publish", creation_id=container)["id"]
    link = graph("GET", media_id, fields="permalink").get("permalink", media_id)
    log(f"Instagram published: {link}")
    return {"link": link, "id": media_id}


PLATFORMS = {"youtube": post_youtube, "instagram": post_instagram}


def notify_done(state):
    if not state.get("issue") or not os.environ.get("GITHUB_TOKEN"):
        return
    import gh
    links = "\n".join(f"- {k}: {v['link']}" for k, v in state.items() if isinstance(v, dict) and v.get("link"))
    gh.comment(state["issue"], "Posted:\n" + links)
    gh.close(state["issue"])


def video_file(folder):
    """Path of the video to upload. Long videos are stored as video.mp4.part00, part01...
    (GitHub's 100 MB file limit) and joined into a temp file outside the repo."""
    single = folder / "video.mp4"
    if single.exists():
        return single
    parts = sorted(folder.glob("video.mp4.part*"))
    if not parts:
        return None
    joined = Path(tempfile.gettempdir()) / f"{folder.name}.mp4"
    if not joined.exists():
        with open(joined, "wb") as out:
            for part in parts:
                out.write(part.read_bytes())
        log(f"[{folder.name}] joined {len(parts)} parts")
    return joined


def main():
    if not QUEUE.exists():
        log("No queue/ folder.")
        return 0
    folders = sorted(p for p in QUEUE.iterdir() if p.is_dir() and (p / "post.json").exists())
    failures = 0
    for folder in folders:
        cfg = load_json(folder / "post.json", {})
        if cfg.get("approved") is not True:
            log(f"[{folder.name}] not approved yet")
            continue
        if video_file(folder) is None:
            log(f"[{folder.name}] video.mp4 missing, skipped")
            continue
        when = parse_time(cfg.get("post_after"))
        if when and now_utc() < when:
            log(f"[{folder.name}] waiting until {when.isoformat()}")
            continue
        state_path = folder / "status.json"
        state = load_json(state_path, {})
        for name in cfg.get("platforms", ["youtube", "instagram"]):
            if state.get(name, {}).get("ok"):
                continue
            if state.get(name, {}).get("tries", 0) >= MAX_TRIES:
                log(f"[{folder.name}] {name} failed {MAX_TRIES} times, not retrying. See status.json")
                continue
            log(f"[{folder.name}] posting to {name}")
            try:
                res = PLATFORMS[name](folder, cfg)
                state[name] = {"ok": True, **res, "at": now_utc().isoformat()}
            except Exception as e:
                if isinstance(e, KeyError):
                    e = RuntimeError(f"Missing GitHub secret {e}")
                failures += 1
                tries = state.get(name, {}).get("tries", 0) + 1
                state[name] = {"ok": False, "error": redact(e)[:500], "tries": tries}
                log(f"[{folder.name}] {name} FAILED: {e}")
                if tries >= MAX_TRIES and state.get("issue") and os.environ.get("GITHUB_TOKEN"):
                    import gh
                    gh.comment(state["issue"], f"{name} failed {MAX_TRIES} times, so it stopped trying: {redact(e)[:300]}")
            save_json(state_path, state)
        if all(state.get(n, {}).get("ok") for n in cfg.get("platforms", ["youtube", "instagram"])):
            POSTED.mkdir(exist_ok=True)
            target = POSTED / folder.name
            if target.exists():
                shutil.rmtree(target)
            shutil.move(str(folder), str(target))
            (target / "video.mp4").unlink(missing_ok=True)
            for part in target.glob("video.mp4.part*"):
                part.unlink()
            notify_done(state)
            log(f"[{folder.name}] done, moved to posted/")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
