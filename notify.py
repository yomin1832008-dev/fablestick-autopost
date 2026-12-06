"""Open one GitHub issue per new post in queue/ so the owner gets a preview email.

The owner can reply to that email (or comment on the issue) with:
  /stop              -> the post is held and will not go out
  /fix what to change -> held, and the next production run remakes it
Doing nothing means the post goes out at its scheduled time.
"""
import datetime as dt
import json
import os
from pathlib import Path

import gh

ROOT = Path(__file__).resolve().parent
QUEUE = ROOT / "queue"
REPO = os.environ.get("GITHUB_REPOSITORY", "")
SHA = os.environ.get("GITHUB_SHA", "main")
OWNER = REPO.split("/")[0] if REPO else ""
PKT = dt.timezone(dt.timedelta(hours=5))


def raw(path):
    return f"https://raw.githubusercontent.com/{REPO}/{SHA}/{path.relative_to(ROOT).as_posix()}"


def when_text(value):
    if not value:
        return "as soon as possible"
    t = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=PKT)
    pk = t.astimezone(PKT).strftime("%a %d %b, %I:%M %p")
    ny = t.astimezone(dt.timezone(dt.timedelta(hours=-5))).strftime("%I:%M %p")
    return f"{pk} Pakistan time (about {ny} New York)"


def concepts():
    """Long-form concept pitches: state/concepts/<id>.md -> one GitHub issue each."""
    folder = ROOT / "state" / "concepts"
    if not folder.exists():
        return
    issued_path = folder / "issued.json"
    issued = json.loads(issued_path.read_text()) if issued_path.exists() else {}
    for f in sorted(folder.glob("*.md")):
        cid = f.stem
        if cid in issued:
            continue
        text = f.read_text(encoding="utf-8").strip()
        title = text.splitlines()[0].lstrip("# ").strip() if text else cid
        body = (f"@{OWNER} new long-form concept.\n\n{text}\n\n---\n"
                "The film is being made now. Reply `/stop` to cancel it or `/fix what to change` to steer it.\n"
                f"<!-- concept:{cid} -->")
        issued[cid] = gh.create_issue(f"[Concept] {title}", body, ["concept"])
        print(f"concept {cid} -> issue #{issued[cid]}")
    issued_path.write_text(json.dumps(issued, indent=2) + "\n")


def main():
    concepts()
    if not QUEUE.exists():
        return
    for folder in sorted(p for p in QUEUE.iterdir() if p.is_dir()):
        post_path, state_path = folder / "post.json", folder / "status.json"
        parts = sorted(folder.glob("video.mp4.part*"))
        if not post_path.exists() or not ((folder / "video.mp4").exists() or parts):
            continue
        state = json.loads(state_path.read_text()) if state_path.exists() else {}
        if state.get("issue"):
            continue
        cfg = json.loads(post_path.read_text())
        yt, ig = cfg.get("youtube", {}), cfg.get("instagram", {})
        cover = folder / "cover.jpg"
        meta = cfg.get("meta", {})
        body = [
            f"@{OWNER} new Fablestick reel is ready.",
            "",
            f"**Goes live:** {when_text(cfg.get('post_after'))}",
            f"**Platforms:** {', '.join(cfg.get('platforms', []))}",
            "",
            (f"**Watch the reel:** {raw(folder / 'video.mp4')}" if not parts else
             f"**Long video** in {len(parts)} parts (GitHub size limit). Watch the preview: "
             + (raw(folder / 'preview.mp4') if (folder / 'preview.mp4').exists() else "no preview file")),
        ]
        if cover.exists():
            body += ["", "**Cover (from the video):**", f"![cover]({raw(cover)})"]
        cover_ai = folder / "cover_ai.jpg"
        if cover_ai.exists():
            body += ["", "**AI cover option (Gemini)** - reply `/cover ai` to use this one instead:",
                     f"![cover ai]({raw(cover_ai)})"]
        changed = state.get("gemini", {}).get("changed") if isinstance(state.get("gemini"), dict) else None
        if changed:
            body += ["", f"Gemini improved the {' and '.join(changed)} (original kept in post.json meta)."]
        if meta:
            body += ["", f"**Topic:** {meta.get('topic', '')}",
                     f"**Why this topic:** {meta.get('why', '')}",
                     f"**Quality score:** {meta.get('score', '')}"]
        body += [
            "", "**YouTube title:** " + yt.get("title", ""),
            "", "**Instagram caption:**", "```", ig.get("caption", ""), "```",
            "", "---",
            "**Do nothing** and it posts automatically at the time above.",
            "Reply to this email (or comment here) with:",
            "- `/stop` to hold it",
            "- `/fix what to change` to hold it and get a remade version",
            "- `/cover ai` to use the Gemini cover",
            "- `/approve` to post it now",
            "- also anywhere: `/status`, `/lessons`, `/report`, `/idea <your idea>`, `/run short|long`, `/bank`",
            f"<!-- slug:{folder.name} -->",
        ]
        kind = "Long video" if cfg.get("meta", {}).get("format") == "long" else "Reel"
        number = gh.create_issue(f"[{kind}] {yt.get('title') or folder.name}", "\n".join(body), ["reel"])
        state["issue"] = number
        state_path.write_text(json.dumps(state, indent=2) + "\n")
        print(f"[{folder.name}] preview issue #{number}")


if __name__ == "__main__":
    main()
