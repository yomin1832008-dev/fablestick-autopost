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


def pick(kind):
    env = os.environ.get("GEMINI_IMAGE_MODEL" if kind == "image" else "GEMINI_TEXT_MODEL")
    if env:
        return env
    names = _list_models()
    if kind == "image":
        cands = [n for n in names if "image" in n and "gemini" in n and "preview" not in n] or \
                [n for n in names if "image" in n and "gemini" in n]
        cands.sort(key=lambda n: ("lite" in n, -_version(n), "pro" in n))
    else:
        bad = ("image", "tts", "audio", "live", "embedding", "lite", "nano", "gemma", "robotics", "computer")
        cands = [n for n in names if n.startswith("gemini") and "flash" in n and not any(b in n for b in bad)]
        cands.sort(key=lambda n: ("preview" in n or "exp" in n, -_version(n)))
    if not cands:
        raise RuntimeError(f"No Gemini {kind} model available for this key")
    return cands[0]


def _post(model, body):
    print(f"gemini model: {model}", flush=True)
    r = requests.post(f"{API}/models/{model}:generateContent", headers=_headers(), json=body, timeout=420)
    if r.status_code >= 400:
        raise RuntimeError(f"Gemini {model} error {r.status_code}: {r.text[:300]}")
    return r.json()


def text(prompt, as_json=False):
    gen = {"thinkingConfig": {"thinkingLevel": "low"}}
    if as_json:
        gen["responseMimeType"] = "application/json"
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": gen}
    model = pick("text")
    try:
        data = _post(model, body)
    except RuntimeError as e:  # model without thinkingLevel support
        if "400" not in str(e):
            raise
        gen.pop("thinkingConfig")
        data = _post(model, body)
    parts = data["candidates"][0]["content"]["parts"]
    out = "".join(p.get("text", "") for p in parts)
    return json.loads(out) if as_json else out


def image(prompt, aspect="9:16"):
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": aspect}},
    }
    model = pick("image")
    try:
        data = _post(model, body)
    except RuntimeError:  # older models do not take imageConfig
        body["generationConfig"] = {"responseModalities": ["TEXT", "IMAGE"]}
        data = _post(model, body)
    for part in data["candidates"][0]["content"]["parts"]:
        inline = part.get("inlineData") or part.get("inline_data")
        if inline and inline.get("data"):
            return base64.b64decode(inline["data"])
    raise RuntimeError("Gemini returned no image")
