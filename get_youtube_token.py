"""Run once on your Mac to get the YouTube refresh token.

  pip3 install google-auth-oauthlib
  python3 get_youtube_token.py

Put the downloaded OAuth client JSON from Google Cloud next to this file and
name it client_secret.json. A browser window opens: sign in with the account
that owns the Fablestick channel, choose the Fablestick channel, click
Advanced > Go to Fablestick Auto, then Allow.
"""
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]

secret = Path(__file__).with_name("client_secret.json")
if not secret.exists():
    raise SystemExit("client_secret.json not found next to this script.")

flow = InstalledAppFlow.from_client_secrets_file(str(secret), SCOPES)
creds = flow.run_local_server(port=8080, access_type="offline", prompt="consent")

print("\nYT_CLIENT_ID      =", creds.client_id)
print("YT_CLIENT_SECRET  = (the client secret from client_secret.json)")
print("YT_REFRESH_TOKEN  =", creds.refresh_token)
print("\nCopy these into GitHub Secrets. Do not share them with anyone.")
