"""LinkedIn OAuth (3-legged) and publishing via the official API.

Setup: create an app at https://www.linkedin.com/developers/apps, add the products
"Share on LinkedIn" and "Sign In with LinkedIn using OpenID Connect", and add
http://localhost:8765/callback as an authorized redirect URL.
"""
import json
import os
import re
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import requests

CLIENT_ID = os.getenv("LINKEDIN_CLIENT_ID", "")
CLIENT_SECRET = os.getenv("LINKEDIN_CLIENT_SECRET", "")
REDIRECT_URI = "http://localhost:8765/callback"
SCOPES = "openid profile w_member_social"
TOKEN_FILE = Path(__file__).parent / ".linkedin_token.json"
API_VERSION = os.getenv("LINKEDIN_API_VERSION", "202511")  # YYYYMM, update if LinkedIn sunsets it


def authenticate() -> None:
    """Open the browser, let the user approve, store the access token locally."""
    if not CLIENT_ID or not CLIENT_SECRET:
        raise SystemExit("Set LINKEDIN_CLIENT_ID and LINKEDIN_CLIENT_SECRET first.")
    state = secrets.token_urlsafe(16)
    result: dict = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            q = parse_qs(urlparse(self.path).query)
            result["code"] = q.get("code", [None])[0]
            result["state"] = q.get("state", [None])[0]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Authorized. You can close this tab.")

        def log_message(self, *a):
            pass

    server = HTTPServer(("localhost", 8765), Handler)
    url = "https://www.linkedin.com/oauth/v2/authorization?" + urlencode({
        "response_type": "code", "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI, "state": state, "scope": SCOPES})
    webbrowser.open(url)
    t = threading.Thread(target=server.handle_request)
    t.start()
    t.join(timeout=180)
    server.server_close()

    if result.get("state") != state or not result.get("code"):
        raise SystemExit("Authorization failed or timed out.")
    r = requests.post("https://www.linkedin.com/oauth/v2/accessToken", data={
        "grant_type": "authorization_code", "code": result["code"],
        "redirect_uri": REDIRECT_URI, "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET}, timeout=30)
    r.raise_for_status()
    TOKEN_FILE.write_text(json.dumps(r.json()))
    TOKEN_FILE.chmod(0o600)
    print("LinkedIn connected. Token saved locally.")


def _token() -> str:
    if not TOKEN_FILE.exists():
        raise SystemExit("Not connected. Run: python cli.py auth")
    return json.loads(TOKEN_FILE.read_text())["access_token"]


def _escape(text: str) -> str:
    # LinkedIn "little text" reserves these characters; '#' is left alone so hashtags work.
    return re.sub(r"([\\|{}@\[\]()<>*_~])", r"\\\1", text)


def publish(text: str) -> str:
    """Publish a text post to the authenticated member's feed. Returns the post id."""
    token = _token()
    me = requests.get("https://api.linkedin.com/v2/userinfo",
                      headers={"Authorization": f"Bearer {token}"}, timeout=30)
    me.raise_for_status()
    r = requests.post(
        "https://api.linkedin.com/rest/posts",
        headers={"Authorization": f"Bearer {token}",
                 "Linkedin-Version": API_VERSION,
                 "X-Restli-Protocol-Version": "2.0.0"},
        json={"author": f"urn:li:person:{me.json()['sub']}",
              "commentary": _escape(text), "visibility": "PUBLIC",
              "distribution": {"feedDistribution": "MAIN_FEED",
                               "targetEntities": [], "thirdPartyDistributionChannels": []},
              "lifecycleState": "PUBLISHED", "isReshareDisabledByAuthor": False},
        timeout=30)
    r.raise_for_status()
    return r.headers.get("x-restli-id", "ok")
