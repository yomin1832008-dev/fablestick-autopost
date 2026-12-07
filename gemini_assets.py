"""For each new post in queue/: Gemini writes title/caption variants (and keeps the best)
and makes an alternative AI cover (cover_ai.jpg) that Usama can choose with /cover ai.

Runs before notify.py, so the preview email shows the final text and both covers.
Any Gemini failure is logged and skipped: the post still goes out as Claude made it.
"""
import io
import json
import re
from pathlib import Path

import gemini

ROOT = Path(__file__).resolve().parent
QUEUE = ROOT / "queue"
SLOP = ("delve", "tapestry", "unleash", "elevate", "game-changer", "journey", "embark", "testament")


def clean_caption(c):
    c = re.sub(r"\s*[—–]\s*", ", ", c).replace("?, ", "? ").replace("!, ", "! ")
    tags = re.findall(r"#\w+", c)
    for t in tags[5:]:
        c = c.replace(t, "")
    return re.sub(r"[ \t]+\n", "\n", c).strip()


def ok_text(s):
    low = s.lower()
    return not any(w in low for w in SLOP)


def variants(folder, cfg):
    yt, ig, meta = cfg.get("youtube", {}), cfg.get("instagram", {}), cfg.get("meta", {})
    long = meta.get("format") == "long"
    limit = 60 if long else 70
    prompt = f"""You are a top short-form and YouTube packaging expert for "Fablestick", an English stickman story channel.
Video: {"8-10 minute YouTube film" if long else "45-60 s vertical reel for YouTube Shorts and Instagram Reels"}.
Topic: {meta.get('topic', '')}
Genre: {meta.get('genre', meta.get('trait', ''))}
Opening line: {meta.get('hook', '')}
Current YouTube title: {yt.get('title', '')}
Current Instagram caption: {ig.get('caption', '')}

Write 5 alternative YouTube titles (under {limit} characters, curiosity without lying, search words people type, no clickbait that the video does not pay off)
{"" if long else "and 5 alternative Instagram captions (first line a hook or question that invites comments, 2-4 short lines, one clear ask, max 5 specific hashtags, no em dashes, no corporate words)"}.
Then score every option AND the current ones 1-10 for: scroll-stopping power, click/comment potential, honesty to the story, fit for a 13-35 global English audience.
Return JSON: {{"titles":[{{"text":"","score":0}}], "captions":[{{"text":"","score":0}}], "current_title_score":0, "current_caption_score":0}}"""
    data = gemini.text(prompt, as_json=True)
    (folder / "variants.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    changed = []
    titles = [t for t in data.get("titles", []) if len(t.get("text", "")) <= limit and ok_text(t.get("text", ""))]
    if titles:
        best = max(titles, key=lambda t: t.get("score", 0))
        if best.get("score", 0) > data.get("current_title_score", 10) and yt.get("title"):
            meta["original_title"] = yt["title"]
            yt["title"] = best["text"].strip()
            changed.append("title")
    caps = [c for c in data.get("captions", []) if ok_text(c.get("text", ""))]
    if caps and ig.get("caption"):
        best = max(caps, key=lambda c: c.get("score", 0))
        if best.get("score", 0) > data.get("current_caption_score", 10):
            meta["original_caption"] = ig["caption"]
            ig["caption"] = clean_caption(best["text"])
            # keep hashtags: if the new caption has fewer than 3, reuse the original's tags
            if len(re.findall(r"#\w+", ig["caption"])) < 3:
                orig_tags = re.findall(r"#\w+", meta["original_caption"])[:5]
                if orig_tags:
                    ig["caption"] = ig["caption"].rstrip() + "\n\n" + " ".join(orig_tags)
            changed.append("caption")
    return changed


def ai_cover(folder, cfg):
    from PIL import Image
    meta, yt = cfg.get("meta", {}), cfg.get("youtube", {})
    long = meta.get("format") == "long"
    aspect = "16:9" if long else "9:16"
    size = (1280, 720) if long else (1080, 1920)
    prompt = f"""Create a {'YouTube thumbnail' if long else 'vertical reel cover'} for a cinematic stickman animation.
Story: {meta.get('topic', '')}. Title: {yt.get('title', '')}.
Style: clean 2D stickman figure (round head, thick black outline, a teal scarf around the neck, big expressive eyes) in a detailed, moody, vibrant cinematic scene with strong rim light and high contrast.
One bold short text of 1-3 words in a heavy sans-serif font {'(include the key number if there is one)' if long else ''}, large and readable on a phone{', placed in the upper half' if not long else ''}.
No real people, no logos, no brand names, no watermarks, nothing gory."""
    raw = gemini.image(prompt, aspect=aspect)
    img = Image.open(io.BytesIO(raw)).convert("RGB")
    img = img.resize(size, Image.LANCZOS) if img.size != size else img
    out = folder / "cover_ai.jpg"
    q = 90
    while True:
        img.save(out, "JPEG", quality=q, optimize=True)
        if out.stat().st_size < 1_900_000 or q <= 50:
            break
        q -= 10


def main():
    if not gemini.available():
        print("GEMINI_API_KEY not set, skipping")
        return
    if not QUEUE.exists():
        return
    for folder in sorted(p for p in QUEUE.iterdir() if p.is_dir()):
        post_path, state_path = folder / "post.json", folder / "status.json"
        if not post_path.exists():
            continue
        state = json.loads(state_path.read_text()) if state_path.exists() else {}
        if state.get("gemini") or state.get("issue"):
            continue
        cfg = json.loads(post_path.read_text())
        result = {}
        try:
            result["changed"] = variants(folder, cfg)
            post_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")
        except Exception as e:
            print(f"[{folder.name}] variants skipped: {str(e)[:200]}")
        try:
            ai_cover(folder, cfg)
            result["cover_ai"] = True
        except Exception as e:
            print(f"[{folder.name}] AI cover skipped: {str(e)[:200]}")
        state["gemini"] = result or {"skipped": True}
        state_path.write_text(json.dumps(state, indent=2) + "\n")
        print(f"[{folder.name}] gemini: {result}")


if __name__ == "__main__":
    main()
