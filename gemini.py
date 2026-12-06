"""Small Gemini API helper (REST, no SDK). Uses the GEMINI_API_KEY secret.

Models are picked automatically from the models this key can use, so a renamed
or retired model does not break the pipeline. Override with GEMINI_TEXT_MODEL /
GEMINI_IMAGE_MODEL if needed.
"""
import base64
import json
import os
import re

import requests

API = "https://generativelanguage.googleapis.com/v1beta"
_models = None


def available():
    return bool(os.environ.get("GEMINI_API_KEY"))


def _headers():
    return {"x-goog-api-key": os.environ["GEMINI_API_KEY"], "Content-Type": "application/json"}


def _list_models():
    global _models
    if _models is None:
        names, token = [], None
        while True:
            params = {"pageSize": 200}
            if token:
                params["pageToken"] = token
            r = requests.get(f"{API}/models", headers=_headers(), params=params, timeout=30)
            r.raise_for_status()
            data = r.json()
            for m in data.get("models", []):
                if "generateContent" in m.get("supportedGenerationMethods", []):
                    names.append(m["name"].split("/", 1)[-1])
            token = data.get("nextPageToken")
            if not token:
                break
        _models = names
    return _models


def _version(name):
    nums = re.findall(r"\d+(?:\.\d+)?", name)
    return float(nums[0]) if nums else 0.0


PREFERRED = {
    "text": ["gemini-3.1-flash", "gemini-3-flash", "gemini-2.5-flash"],
    "image": ["gemini-3.1-flash-image", "gemini-3-pro-image", "gemini-2.5-flash-image"],
}
_working = {}


def candidates(kind):
    env = os.environ.get("GEMINI_IMAGE_MODEL" if kind == "image" else "GEMINI_TEXT_MODEL")
    if env:
        return [env]
    names = _list_models()
    if kind == "image":
        rest = [n for n in names if "image" in n and n.startswith("gemini")]
        rest.sort(key=lambda n: ("preview" in n or "exp" in n, "lite" in n, -_version(n)))
    else:
        bad = ("image", "tts", "audio", "live", "embedding", "nano", "gemma", "robotics", "computer", "think", "deep")
        # lite models sort last but stay as a fast fallback
        rest = [n for n in names if n.startswith("gemini") and "flash" in n and not any(b in n for b in bad)]
        rest.sort(key=lambda n: ("preview" in n or "exp" in n, "lite" in n, -_version(n)))
    pref = [n for n in PREFERRED[kind] if n in names]
    out = pref + [n for n in rest if n not in pref]
    if not out:
        raise RuntimeError(f"No Gemini {kind} model available for this key")
    return out[:8]


def pick(kind):
    return _working.get(kind) or candidates(kind)[0]


def _post(model, body, timeout=150):
    print(f"gemini model: {model}", flush=True)
    r = requests.post(f"{API}/models/{model}:generateContent", headers=_headers(), json=body, timeout=timeout)
    if r.status_code >= 400:
        raise RuntimeError(f"Gemini {model} error {r.status_code}: {r.text[:300]}")
    return r.json()


def _run(kind, body, alt_body=None):
    """Try the candidate models in order until one answers. Busy models (429/503) get two retries."""
    import time
    last = None
    order = ([_working[kind]] if kind in _working else []) + candidates(kind)
    for model in dict.fromkeys(order):
        bodies = [body] + ([alt_body] if alt_body else [])
        i, tries = 0, 0
        while i < len(bodies):
            try:
                data = _post(model, bodies[i], timeout=120)
                _working[kind] = model
                return data
            except (requests.Timeout, requests.ConnectionError) as e:
                last = e
                print(f"{model} timed out, trying the next model", flush=True)
                break
            except RuntimeError as e:
                last = e
                msg = str(e)
                if (" 503" in msg or " 429" in msg) and tries < 2:
                    tries += 1
                    time.sleep(20 * tries)
                    continue
                if " 400" in msg and i + 1 < len(bodies):
                    i += 1
                    continue
                print(msg[:160], flush=True)
                break
    raise RuntimeError(f"all Gemini {kind} models failed: {last}")


def text(prompt, as_json=False):
    gen = {"thinkingConfig": {"thinkingLevel": "low"}}
    plain = {}
    if as_json:
        gen["responseMimeType"] = plain["responseMimeType"] = "application/json"
    contents = [{"role": "user", "parts": [{"text": prompt}]}]
    data = _run("text", {"contents": contents, "generationConfig": gen},
                {"contents": contents, "generationConfig": plain})
    parts = data["candidates"][0]["content"]["parts"]
    out = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    return json.loads(out) if as_json else out


def image(prompt, aspect="9:16"):
    contents = [{"role": "user", "parts": [{"text": prompt}]}]
    data = _run("image",
                {"contents": contents, "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": aspect}}},
                {"contents": contents, "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}})
    for part in data["candidates"][0]["content"]["parts"]:
        inline = part.get("inlineData") or part.get("inline_data")
        if inline and inline.get("data"):
            return base64.b64decode(inline["data"])
    raise RuntimeError("Gemini returned no image")
