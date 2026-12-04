"""Collect performance numbers for posted reels into learning/analytics.json.

The daily production run reads this file to learn which topics, hooks and
time slots work. Missing numbers are skipped, never guessed.
"""
import datetime as dt
import json
import os
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
POSTED = ROOT / "posted"
OUT = ROOT / "learning" / "analytics.json"
GRAPH = "https://graph.facebook.com/" + os.environ.get("GRAPH_VERSION", "v26.0")


def youtube_stats(ids):
    if not ids or not os.environ.get("YT_REFRESH_TOKEN"):
        return {}
    from post import youtube_client
    out = {}
    yt = youtube_client()
    for i in range(0, len(ids), 50):
        resp = yt.videos().list(part="statistics", id=",".join(ids[i:i + 50])).execute()
        for item in resp.get("items", []):
            s = item.get("statistics", {})
            out[item["id"]] = {k: int(s[k]) for k in ("viewCount", "likeCount", "commentCount") if k in s}
    return out


def instagram_stats(media_id):
    token = os.environ.get("IG_ACCESS_TOKEN")
    if not token or not media_id:
        return {}
    h = {"Authorization": "Bearer " + token}
    data = {}
    r = requests.get(f"{GRAPH}/{media_id}", headers=h,
                     params={"fields": "like_count,comments_count"}, timeout=30).json()
    for k in ("like_count", "comments_count"):
        if k in r:
            data[k] = r[k]
    ins = requests.get(f"{GRAPH}/{media_id}/insights", headers=h,
                       params={"metric": "views,reach,saved,shares"}, timeout=30).json()
    for m in ins.get("data", []):
        vals = m.get("values") or [{}]
        if "value" in vals[0]:
            data[m["name"]] = vals[0]["value"]
    return data


def main():
    rows = []
    for folder in sorted(p for p in POSTED.iterdir() if p.is_dir()) if POSTED.exists() else []:
        if folder.name.startswith("test-"):
            continue
        cfg = json.loads((folder / "post.json").read_text())
        state = json.loads((folder / "status.json").read_text()) if (folder / "status.json").exists() else {}
        rows.append({"slug": folder.name, "cfg": cfg, "state": state})
    yt_ids = [r["state"]["youtube"]["id"] for r in rows if r["state"].get("youtube", {}).get("id")]
    try:
        yts = youtube_stats(yt_ids)
    except Exception as e:  # keep going without YouTube numbers
        print("YouTube stats skipped:", e)
        yts = {}
    report = []
    for r in rows:
        meta, st = r["cfg"].get("meta", {}), r["state"]
        entry = {
            "slug": r["slug"],
            "topic": meta.get("topic"),
            "hook": meta.get("hook"),
            "genre": meta.get("genre"),
            "slot": meta.get("slot"),
            "posted_at": (st.get("instagram") or st.get("youtube") or {}).get("at"),
            "youtube": yts.get(st.get("youtube", {}).get("id"), {}),
        }
        try:
            entry["instagram"] = instagram_stats(st.get("instagram", {}).get("id"))
        except Exception as e:
            print("Instagram stats skipped for", r["slug"], e)
            entry["instagram"] = {}
        report.append(entry)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"updated": dt.datetime.now(dt.timezone.utc).isoformat(),
                               "posts": report}, indent=2, ensure_ascii=False) + "\n")
    print(f"analytics for {len(report)} posts")


if __name__ == "__main__":
    main()
