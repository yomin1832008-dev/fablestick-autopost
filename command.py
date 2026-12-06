"""Handle /stop and /fix replies on a reel preview issue."""
import datetime as dt
import json
import os
import re
from pathlib import Path

import gh

ROOT = Path(__file__).resolve().parent
FEEDBACK = ROOT / "learning" / "feedback.md"


def main():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    comment = event["comment"]
    issue = event["issue"]
    if comment["user"]["login"].lower() != os.environ["GITHUB_REPOSITORY_OWNER"].lower():
        return
    first = comment["body"].strip().splitlines()[0].strip() if comment["body"].strip() else ""
    cover_cmd = re.match(r"^/?cover\s+ai\b", first, re.I)
    m = re.match(r"^/?(stop|fix)\b[:\s-]*(.*)$", first, re.I)
    if not m and not cover_cmd:
        return
    action, note = m.group(1).lower(), m.group(2).strip()
    slug = re.search(r"<!-- slug:(.+?) -->", issue.get("body") or "")
    if not slug:
        gh.comment(issue["number"], "Could not find which post this is.")
        return
    folder = ROOT / "queue" / slug.group(1)
    post_path = folder / "post.json"
    if not post_path.exists():
        gh.comment(issue["number"], "This post is not in the queue any more (it may already be posted).")
        return
    if cover_cmd:
        ai = folder / "cover_ai.jpg"
        if not ai.exists():
            gh.comment(issue["number"], "There is no AI cover for this post.")
            return
        (folder / "cover.jpg").replace(folder / "cover_engine.jpg") if (folder / "cover.jpg").exists() else None
        ai.replace(folder / "cover.jpg")
        gh.comment(issue["number"], "Done: the Gemini cover will be used.")
        return
    cfg = json.loads(post_path.read_text())
    cfg["approved"] = False
    cfg["hold"] = {"action": action, "note": note,
                   "at": dt.datetime.now(dt.timezone.utc).isoformat()}
    post_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")
    FEEDBACK.parent.mkdir(exist_ok=True)
    with FEEDBACK.open("a", encoding="utf-8") as f:
        topic = cfg.get("meta", {}).get("topic", slug.group(1))
        f.write(f"- {dt.date.today()} /{action} on \"{topic}\": {note or '(no reason given)'}\n")
    if action == "stop":
        gh.comment(issue["number"], "Held. This reel will not be posted.")
        gh.close(issue["number"])
    else:
        gh.comment(issue["number"], f"Held for a fix: \"{note}\". The next production run will remake it.")


if __name__ == "__main__":
    main()
