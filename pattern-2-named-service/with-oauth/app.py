"""Pattern 2, variant B — your app as an OAuth2/OIDC client of the hub.

Since JupyterHub 6.3 (what hub.nfdi-jupyter.de runs) the hub is a full
OpenID Connect provider: discovery at <hub>/hub/.well-known/openid-
configuration, signed id_token (RS256) verifiable against
<hub>/hub/.well-known/jwks.json. Request scope 'openid' (env SCOPE below)
and the token response carries an id_token next to the access_token.
Identity via whoami works with or without it. This file implements the
authorization-code flow by hand, all five steps, so you can see exactly
what the hub gives you:

  1. redirect  -> <hub>/hub/api/oauth2/authorize?response_type=code&...
  2. callback  <- ?code=...&state=...
  3. token     -> POST <hub>/hub/api/oauth2/token   (client credentials)
  4. whoami    -> GET  <hub>/hub/api/user           (token -> username!)
  5. act       -> POST <hub>/hub/api/users/<name>/server  (start their server)

You do NOT have to hand-roll this in production: jupyterhub.services.auth
.HubOAuth (pip install jupyterhub) wraps steps 1-4, and since the hub
speaks OIDC any standard library (Authlib, NextAuth, ...) works too. This
example exists to make the mechanics auditable.

Run:  see ../index.html ("Run the demos locally") — needs client_id/secret
from a service registration on the hub you point HUB_URL at.
"""
import os
import secrets
from functools import wraps

import requests
from flask import Flask, redirect, render_template_string, request, session, abort

HUB_URL = os.environ.get("HUB_URL", "https://hub-staging.nfdi-jupyter.de")
CLIENT_ID = os.environ["CLIENT_ID"]
CLIENT_SECRET = os.environ["CLIENT_SECRET"]
REDIRECT_URI = os.environ.get("OAUTH_REDIRECT_URI", "http://localhost:9000/callback")
SCOPE = os.environ.get("SCOPE", "")          # e.g. "openid" -> token response gains an id_token
API = HUB_URL + "/hub/api"

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", secrets.token_hex(16))


# ------------------------------------------------------------- step 1 ----
@app.route("/")
def home():
    if not session.get("access_token"):
        state = secrets.token_urlsafe(16)
        session["oauth_state"] = state
        url = (f"{API}/oauth2/authorize?response_type=code"
               f"&client_id={CLIENT_ID}&redirect_uri={REDIRECT_URI}&state={state}")
        if SCOPE:
            url += f"&scope={SCOPE.replace(' ', '%20')}"
        return render_template_string(PAGE, body=
            '<p><a class="btn" href="%s">Sign in with Jupyter4NFDI</a></p>'
            '<p class="muted">this is the whole login UI — the rest is hub business</p>' % url)
    return render_template_string(PAGE, body=dashboard_html())


# ---------------------------------------------------------- steps 2+3 ----
@app.route("/callback")
def callback():
    if request.args.get("state") != session.pop("oauth_state", None):
        abort(403, "state mismatch")
    if "code" not in request.args:
        abort(400, request.args.get("error", "no authorization code"))
    r = requests.post(f"{API}/oauth2/token", data={
        "grant_type": "authorization_code",
        "code": request.args["code"],
        "redirect_uri": REDIRECT_URI,
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
    }, timeout=30)
    r.raise_for_status()
    tok = r.json()
    # scopes we agreed on at registration (e.g. 'servers access:servers')
    # are baked into this user-bound API token:
    session["access_token"] = tok["access_token"]
    if "id_token" in tok:        # scope 'openid' was requested -> OIDC identity token
        session["id_token"] = tok["id_token"]
    return redirect("/")


def hub_token(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if not session.get("access_token"):
            return redirect("/")
        return f(*a, **kw)
    return wrapper


def hub(method, path, **kw):
    return requests.request(method, API + path,
                            headers={"Authorization": f"token {session['access_token']}"},
                            timeout=30, **kw)


# ------------------------------------------------------------- step 4 ----
@app.route("/api/whoami")
@hub_token
def whoami():
    return hub("GET", "/user").json()      # name, groups, server state


# ------------------------------------------------------------- step 5 ----
@app.route("/start-server", methods=["POST"])
@hub_token
def start_server():
    me = hub("GET", "/user").json()
    r = hub("POST", f"/users/{me['name']}/server",
            json={"options": {"flavor": "m1"}})   # same body the launch form posts
    return {"started": r.status_code in (200, 201, 202), "hub_says": r.text[:400]}


def dashboard_html():
    me = hub("GET", "/user").json()
    srv = me.get("servers", {}).get("", {})
    # JH 6.x server model uses ready/stopped; older hubs used 'running'
    running = srv.get("ready", srv.get("running")) and not srv.get("stopped")
    rows = "<br>".join(f"{k}: <code>{v}</code>" for k, v in me.items() if k != "settings")
    status = "🟢 running — <a href='%s/user/%s/'>open server</a>" % (HUB_URL, me["name"]) \
        if running else "⚪ not running"
    return (f"<p>Authenticated via the hub as <b>{me['name']}</b>. Server: {status}</p>"
            + ("<p>Got an OIDC <code>id_token</code> too (verify it against "
               f"{HUB_URL}/hub/.well-known/jwks.json).</p>" if session.get("id_token") else "")
            + f"<p><form method=post action=/start-server><button class=btn>Start my server (step 5)</button></form></p>"
            f"<pre>{rows}</pre>")


PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>demo-service (variant B)</title>
<style>body{font-family:sans-serif;max-width:640px;margin:3rem auto}
pre{background:#f6f8fa;padding:1rem;border-radius:6px;overflow-x:auto}
.btn{display:inline-block;background:#f37726;color:#fff;padding:.5rem 1rem;border-radius:6px;
text-decoration:none;border:0;font-size:1rem;cursor:pointer}
.muted{color:#777}</style></head><body>
<h1>demo-service (variant B: plain OAuth2)</h1>
{{ body }}
<p class="muted"><a href="/">home</a> · <a href="/api/whoami">/api/whoami</a></p>
</body></html>"""


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "9000")))
