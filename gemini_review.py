"""Daily: Gemini reads the numbers in learning/analytics.json and writes learning/daily_report.md,
a short plain-English report the daily Claude run reads before making new videos."""
import datetime as dt
import json
from pathlib import Path

import gemini

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "learning" / "daily_report.md"


def main():
    if not gemini.available():
        print("GEMINI_API_KEY not set, skipping")
        return
    analytics = ROOT / "learning" / "analytics.json"
    if not analytics.exists():
        print("no analytics yet")
        return
    data = json.loads(analytics.read_text())
    posts = []
    for p in data.get("posts", []):
        meta_path = ROOT / "posted" / p["slug"] / "post.json"
        meta = json.loads(meta_path.read_text()).get("meta", {}) if meta_path.exists() else {}
        posts.append({**p, "meta": meta})
    if not posts:
        print("no posts to review")
        return
    review = (ROOT / "learning" / "review.md").read_text() if (ROOT / "learning" / "review.md").exists() else ""
    prompt = f"""You analyse performance for "Fablestick", a new English stickman story channel (YouTube Shorts, Instagram Reels, YouTube long videos).
Here are all posted videos with their numbers and production notes (JSON):
{json.dumps(posts, ensure_ascii=False)[:30000]}

Earlier lessons:
{review[-6000:]}

Write a short report in Markdown (max 25 lines) with these sections:
## Numbers today (a compact table: video, platform numbers, posted at)
## What worked and why (based only on these numbers, be specific: topic, hook, first frame, length, slot)
## What failed and why
## Do next (3 concrete changes for the next videos)
Never invent numbers. If a number is missing or too early to judge (under 24 h), say so."""
    report = gemini.text(prompt)
    OUT.write_text(f"# Daily report ({dt.date.today()}, by Gemini)\n\n{report.strip()}\n")
    print("daily report written")


if __name__ == "__main__":
    main()
