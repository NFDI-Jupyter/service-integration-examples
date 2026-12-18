"""Pattern 2, variant A — named service WITHOUT its own OAuth/OIDC login.

This is the architecture fairjupyter uses on Jupyter4NFDI: the app is
registered as a *server service* of the hub and is only reachable through
the hub's proxy at /services/demo-service/.  The hub has already
authenticated the user before the request reaches us; it forwards the
user's session cookie, which HubAuth verifies against the hub API (the
service token gets the `cookies` scope automatically for exactly this).

No login redirect, no client_id/secret, no tokens in the browser.
Trade-off: user identity is only as strong as the network boundary — the
app must NOT be exposed anywhere except through the hub proxy.

Run locally with docker compose against a local hub, or just read it:
about 60 lines.
"""
import os
from functools import wraps

from flask import Flask, abort, redirect, render_template_string, request
from jupyterhub.services.auth import HubAuth

# --- set by the hub for every registered server service -------------------
PREFIX = os.environ.get("JUPYTERHUB_SERVICE_PREFIX", "/")       # "/services/demo-service/"
API_URL = os.environ.get("JUPYTERHUB_API_URL", "http://hub:8081/hub/api")
# name of the session cookie the hub proxy forwards for /services/<name>/ paths
COOKIE_NAME = os.environ.get("JUPYTERHUB_COOKIE_NAME", "jupyterhub-services")
# hub login page, derived from the API URL:  .../hub/api  ->  .../hub/login
LOGIN_URL = API_URL.rsplit("/api", 1)[0] + "/login"

auth = HubAuth(
    api_url=API_URL,
    api_token=os.environ["JUPYTERHUB_API_TOKEN"],
    cache_max_age=60,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-me")


def user_from_request():
    """Resolve the hub user from the forwarded session cookie (the normal
    proxied case) or an API token in the Authorization header."""
    value = request.cookies.get(COOKIE_NAME)
    if value:
        user = auth.user_for_cookie(COOKIE_NAME, value)  # verifies + caches
        if user:
            return user
    header = request.headers.get("Authorization", "")        # optional bearer variant
    if header.startswith("token "):
        return auth.user_for_token(header[5:].strip())
    return None


def hub_authenticated(f):
    """Verify the forwarded hub session cookie; send unauthenticated
    visitors to the hub login (which bounces back after login)."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        user = user_from_request()
        if user is None:
            # after a successful hub login the user bounces back to `next`
            return redirect(LOGIN_URL + "?next=" + request.full_path.rstrip("?"))
        return f(user, *args, **kwargs)
    return wrapper


PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>demo service</title>
<style>body{font-family:sans-serif;max-width:640px;margin:3rem auto}
pre{background:#f6f8fa;padding:1rem;border-radius:6px}</style></head><body>
<h1>demo-service (variant A: no OAuth)</h1>
<p>You are authenticated as the hub handed your session cookie to us —
this app never showed a login form of its own.</p>
<p>Hub username: <b>{{ name }}</b></p>
<p>Raw user object from the hub (identity + groups + server state):</p>
<pre>{{ user_json }}</pre>
<p><a href="{{ prefix }}api/whoami">/api/whoami</a> — the same as JSON, for your own frontend.</p>
</body></html>"""


@app.route(PREFIX)
@hub_authenticated
def home(user):
    import json
    return render_template_string(PAGE, name=user["name"],
                                  user_json=json.dumps(user, indent=2), prefix=PREFIX)


@app.route(PREFIX + "api/whoami")
@hub_authenticated
def whoami(user):
    return user


@app.route(PREFIX + "ping")
def ping():
    return "pong"   # no auth — health check endpoint


if __name__ == "__main__":  # local dev without hub -> set JUPYTERHUB_* yourself
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
