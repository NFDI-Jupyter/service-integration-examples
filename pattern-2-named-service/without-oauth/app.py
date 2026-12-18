"""Pattern 2, variant A - named service WITHOUT per-user login of its own.

This is the architecture fairjupyter uses on Jupyter4NFDI (currently on
staging): a page registered as a *server service* of the hub, reachable at
/services/demo-service/, whose features do not need to know *who* the
user is.

Verified against JupyterHub 6.3 (the version hub.nfdi-jupyter.de runs):

* The hub does NOT gate /services/<name>/ for you - requests hit your app
  directly, cookies included. A service that wants to be login-only must
  run the login round-trip itself (below): redirect to <hub>/hub/login,
  and only accept the return visit when the nonce matches. The hub shows
  its (federated) login form to anonymous users, so completing the
  round-trip proves "this browser authenticated at the hub" - but it does
  NOT tell you WHO. That is the honest trade-off of this variant.
* The old cookie-verification scheme (jupyterhub-services cookie +
  GET /hub/api/authorizations/cookie/...) is dead for browsers: JupyterHub
  stopped setting that cookie in version 3.2. For identity use variant B
  (OAuth2/OIDC, ../with-oauth/).

So choose variant A only when knowing the user's hub username is
unnecessary. About 70 lines.
"""
import os
import secrets
from functools import wraps

from flask import Flask, redirect, render_template_string, request, session

# --- set by the hub for every registered server service -------------------
PREFIX = os.environ.get("JUPYTERHUB_SERVICE_PREFIX", "/")       # "/services/demo-service/"
API_URL = os.environ.get("JUPYTERHUB_API_URL", "http://hub:8081/hub/api")
API_TOKEN = os.environ.get("JUPYTERHUB_API_TOKEN")
# hub login page, derived from the API URL:  .../hub/api  ->  .../hub/login
LOGIN_URL = API_URL.rsplit("/api", 1)[0] + "/login"

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-me")


def require_hub_login(f):
    """Gate: send first-time browsers on a hub-login round-trip.

    The hub only bounces `next` back after a real authentication, so a
    matching nonce on the return visit proves hub login. No identity -
    see the module docstring; use variant B when you need the username.
    """
    @wraps(f)
    def wrapper(*args, **kwargs):
        if session.get("hub_login_ok") is not True:
            session["nonce"] = secrets.token_urlsafe(16)
            done = request.url_root.rstrip("/") + request.path + "login-done"
            return redirect(f"{LOGIN_URL}?next={done}?nonce={session['nonce']}")
        return f(*args, **kwargs)
    return wrapper


@app.route(PREFIX.rstrip("/") + "/login-done")
def login_done():
    if request.args.get("nonce") == session.get("nonce"):
        session["hub_login_ok"] = True
    return redirect(PREFIX)


@app.route(PREFIX)
@require_hub_login
def home():
    return render_template_string(PAGE, body=
        "<p>You authenticated at the hub to see this - but this variant does "
        "not know your username (that is variant B's job).</p>"
        "<p>Everything here assumes only: <em>a logged-in hub user is reading</em>. "
        "Perfect for browsing-style tools - a knowledge graph, a docs viewer - "
        "where per-user identity adds nothing.</p>")


@app.route(PREFIX + "api/whoami")
def whoami():
    """Machine access with an API token in the Authorization header
    (your service token, a user token, or variant B's OAuth token)."""
    header = request.headers.get("Authorization", "")
    if header.startswith("token "):
        import requests
        r = requests.get(f"{API_URL}/user", headers={"Authorization": header}, timeout=10)
        return (r.json(), r.status_code)
    return {"error": "send 'Authorization: token <api-token>' - or open the "
                     "page and log in through the hub"}, 401


@app.route(PREFIX + "ping")
def ping():
    return "pong"   # no auth - health check endpoint


PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>demo-service (variant A)</title>
<style>body{font-family:sans-serif;max-width:640px;margin:3rem auto}
p{line-height:1.5}</style></head><body>
<h1>demo-service (variant A: no per-user login)</h1>
{{ body }}
<p style="color:#777"><a href="/">home</a> . <a href="api/whoami">/api/whoami</a></p>
</body></html>"""


if __name__ == "__main__":  # local dev without hub -> set JUPYTERHUB_* yourself
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
