"""Run once on your Mac to get the YouTube refresh token.

  pip3 install google-auth-oauthlib
  python3 get_youtube_token.py

It asks for the client secret (from Google Cloud > Clients > n8n; if you did not
save it, click "Add secret" there and copy the new one). A browser window
opens: sign in with the account that owns the Fablestick channel, choose the
Fablestick channel, click Advanced > Go to Fablestick Auto, then Allow.
"""
from getpass import getpass

from google_auth_oauthlib.flow import InstalledAppFlow

CLIENT_ID = "522575106469-7035d5hkikssbctfvikk4uj647sevb9l.apps.googleusercontent.com"
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]

secret = getpass("Paste the client secret (hidden) and press Enter: ").strip()
config = {
    "installed": {
        "client_id": CLIENT_ID,
        "client_secret": secret,
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
        "redirect_uris": ["http://localhost:8080/"],
    }
}
flow = InstalledAppFlow.from_client_config(config, SCOPES)
creds = flow.run_local_server(port=8080, access_type="offline", prompt="consent")

print("\nAdd these 3 GitHub secrets:")
print("YT_CLIENT_ID      =", CLIENT_ID)
print("YT_CLIENT_SECRET  = the same secret you just pasted")
print("YT_REFRESH_TOKEN  =", creds.refresh_token)
print("\nDo not share the secret or the refresh token with anyone.")
