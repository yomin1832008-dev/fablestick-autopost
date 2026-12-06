"""Handle Usama's replies on GitHub issues (or their email replies).

On a video preview issue:  /stop  /fix <note>  /approve  /cover ai
On a concept issue:        /stop  /fix <note>  (logged for the long-form run)
Anywhere:                  /status  /lessons  /report  /idea <text>  /run short|long  /bank
"""
import datetime as dt
import json
import os
import re
from pathlib import Path

import gh

ROOT = Path(__file__).resolve().parent
FEEDBACK = ROOT / "learning" / "feedback.md"
REQUESTS = ROOT / "state" / "requests.md"
IDEAS = ROOT / "state" / "IDEA_BANK.md"
PKT = dt.timezone(dt.timedelta(hours=5))


def now():
    return dt.datetime.now(dt.timezone.utc)


def append(path, line):
    path.parent.mkdir(exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def read(path, limit=None):
    if not path.exists():
        return "(empty)"
    text = path.read_text(encoding="utf-8").strip()
    return text[-limit:] if limit else text


def schedule_text():
    rows = []
    q = ROOT / "queue"
    for folder in sorted(p for p in q.iterdir() if p.is_dir()) if q.exists() else []:
        pj = folder / "post.json"
        if not pj.exists():
            continue
        cfg = json.loads(pj.read_text())
        state = "held" if not cfg.get("approved") else "ready"
        rows.append(f"| {cfg.get('post_after', 'asap')} | {cfg.get('youtube', {}).get('title', folder.name)} "
                    f"| {', '.join(cfg.get('platforms', []))} | {state} |")
    if not rows:
        return "Nothing in the queue."
    return "| Goes live | Title | Platforms | State |\n|---|---|---|---|\n" + "\n".join(rows)


def global_command(cmd, arg, number):
    if cmd == "status":
        state = read(ROOT / "state" / "state.json")
        gh.comment(number, f"**Queue**\n\n{schedule_text()}\n\n**state.json**\n```json\n{state[:3000]}\n```")
    elif cmd == "lessons":
        rules = read(ROOT / "learning" / "rules.md")
        part = rules.split("## Hook lessons", 1)
        lessons = ("## Hook lessons" + part[1].split("\n## ", 1)[0]) if len(part) > 1 else rules[:3000]
        gh.comment(number, lessons[:6000])
    elif cmd == "report":
        gh.comment(number, read(ROOT / "learning" / "daily_report.md")[:6000])
    elif cmd == "idea":
        if not arg:
            gh.comment(number, "Write the idea after /idea, for example: /idea what if you could pause time for 10 seconds")
            return True
        append(IDEAS, f"- {dt.date.today()} [USAMA] {arg} (enters the next Arena as Pitch D)")
        gh.comment(number, "Saved. It goes into the next Arena as Pitch D.")
    elif cmd in ("run", "bank"):
        what = f"/run {arg}" if cmd == "run" else "/bank (one extra short for RESERVE)"
        append(REQUESTS, f"- [ ] {now().astimezone(PKT):%Y-%m-%d %H:%M} {what}")
        gh.comment(number, f"Logged `{what}`. The next scheduled run will do it first.")
    else:
        return False
    return True


def main():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    comment, issue = event["comment"], event["issue"]
    if comment["user"]["login"].lower() != os.environ["GITHUB_REPOSITORY_OWNER"].lower():
        return
    body = comment["body"].strip()
    first = body.splitlines()[0].strip() if body else ""
    m = re.match(r"^/(\w+)\b[:\s-]*(.*)$", first)
    if not m:
        return
    cmd, arg = m.group(1).lower(), m.group(2).strip()
    number = issue["number"]

    if global_command(cmd, arg, number):
        return
    if cmd not in ("stop", "fix", "approve", "cover"):
        gh.comment(number, "Unknown command. Use /stop, /fix, /approve, /cover ai, /status, /lessons, /report, /idea, /run or /bank.")
        return

    issue_body = issue.get("body") or ""
    concept = re.search(r"<!-- concept:(.+?) -->", issue_body)
    if concept:
        if cmd in ("stop", "fix"):
            append(REQUESTS, f"- [ ] {now().astimezone(PKT):%Y-%m-%d %H:%M} concept {concept.group(1)}: /{cmd} {arg}")
            append(FEEDBACK, f"- {dt.date.today()} /{cmd} on concept {concept.group(1)}: {arg or '(no reason given)'}")
            gh.comment(number, f"Logged /{cmd} for this concept. The long-form run applies it before the film goes live.")
        else:
            gh.comment(number, "On a concept, only /stop and /fix work.")
        return

    slug = re.search(r"<!-- slug:(.+?) -->", issue_body)
    if not slug:
        gh.comment(number, "Could not find which post this is.")
        return
    folder = ROOT / "queue" / slug.group(1)
    post_path = folder / "post.json"
    if not post_path.exists():
        gh.comment(number, "This post is not in the queue any more (it may already be posted).")
        return

    if cmd == "cover":
        ai = folder / "cover_ai.jpg"
        if not arg.lower().startswith("ai") or not ai.exists():
            gh.comment(number, "There is no AI cover for this post." if not ai.exists() else "Use: /cover ai")
            return
        if (folder / "cover.jpg").exists():
            (folder / "cover.jpg").replace(folder / "cover_engine.jpg")
        ai.replace(folder / "cover.jpg")
        gh.comment(number, "Done: the Gemini cover will be used.")
        return

    cfg = json.loads(post_path.read_text())
    if cmd == "approve":
        cfg["approved"] = True
        cfg["post_after"] = now().isoformat()
        cfg.pop("hold", None)
        post_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")
        gh.comment(number, "Approved. It goes out within the next 30 minutes.")
        return

    cfg["approved"] = False
    cfg["hold"] = {"action": cmd, "note": arg, "at": now().isoformat()}
    post_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")
    topic = cfg.get("meta", {}).get("topic", slug.group(1))
    append(FEEDBACK, f"- {dt.date.today()} /{cmd} on \"{topic}\": {arg or '(no reason given)'}")
    if cmd == "stop":
        gh.comment(number, "Held. This video will not be posted.")
        gh.close(number)
    else:
        gh.comment(number, f"Held for a fix: \"{arg}\". The next production run will remake it.")


if __name__ == "__main__":
    main()
