"""Tiny GitHub REST helper used by the workflows (uses the Actions GITHUB_TOKEN)."""
import os

import requests

API = "https://api.github.com"
REPO = os.environ.get("GITHUB_REPOSITORY", "")


def _headers():
    return {
        "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
        "Accept": "application/vnd.github+json",
    }


def create_issue(title, body, labels=None):
    r = requests.post(f"{API}/repos/{REPO}/issues", headers=_headers(),
                      json={"title": title, "body": body, "labels": labels or []}, timeout=30)
    r.raise_for_status()
    return r.json()["number"]


def comment(number, body):
    if not number:
        return
    requests.post(f"{API}/repos/{REPO}/issues/{number}/comments", headers=_headers(),
                  json={"body": body}, timeout=30)


def close(number):
    if not number:
        return
    requests.patch(f"{API}/repos/{REPO}/issues/{number}", headers=_headers(),
                   json={"state": "closed"}, timeout=30)
