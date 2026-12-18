"""Pattern 3 — Serviceuser API: embedded Jupyter for YOUR logged-in users.

Your users log in to YOUR service (below: a deliberately crude demo login —
replace `check_password` with your IdP/session). Your service holds ONE
Jupyter4NFDI service token (scope `custom:serviceusers`) and provisions
hub accounts in its own namespace behind the scenes:

    service:<service-name>:<your-user-name>

Endpoints used (docs: https://nfdi-jupyter.de/docs/integrations/serviceusers/):

    POST   <hub>/hub/api/serviceuser/<user>   create if needed + start server
    GET    <hub>/hub/api/serviceuser/<user>   status  (running / *_pending / stopped)
    DELETE <hub>/hub/api/serviceuser/<user>   stop, optionally delete account

The POST response carries `next_url` (live JupyterLab, short-lived token
embedded) and `logs_url` (SSE spawn logs). That's the entire contract.
"""
import os
import re
from functools import wraps

import requests
from flask import Flask, jsonify, redirect, render_template_string, request, session, url_for

HUB_URL = os.environ.get("HUB_URL", "https://hub-staging.nfdi-jupyter.de")
SERVICE_TOKEN = os.environ["SERVICE_API_TOKEN"]          # registered for you; keep secret
DEMO_PASSWORD = os.environ.get("DEMO_PASSWORD", "demo")  # placeholder for YOUR authn
PORT = int(os.environ.get("PORT", "9100"))

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-me")
API = f"{HUB_URL}/hub/api"
USER_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,31}$")


# ------------------------------------------------------------------ auth --
def check_password(user: str, password: str) -> bool:
    """⚠ DEMO ONLY. In reality: your IdP (OIDC/SAML/LDAP) or your own
    user database. The hub never sees these credentials."""
    return password == DEMO_PASSWORD


def logged_in(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if not session.get("user"):
            return redirect(url_for("login"))
        return f(*a, **kw)
    return wrapper


@app.route("/login", methods=["GET", "POST"])
def login():
    err = None
    if request.method == "POST":
        user = request.form.get("user", "").strip().lower()
        if not USER_RE.match(user):
            err = "username: lowercase, digits, dashes, 2-32 chars"
        elif check_password(user, request.form.get("password", "")):
            session["user"] = user
            return redirect(url_for("home"))
        else:
            err = "wrong password (demo password: set DEMO_PASSWORD, default 'demo')"
    return render_template_string(LOGIN_PAGE, err=err)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# -------------------------------------------------- hub API passthrough --
def hub(method: str, user: str, **kw) -> requests.Response:
    # the hub adds `service:<name>:` itself — always pass the bare user name
    return requests.request(method, f"{API}/serviceuser/{user}",
                            headers={"Authorization": f"token {SERVICE_TOKEN}"},
                            timeout=30, **kw)


@app.route("/")
@logged_in
def home():
    return render_template_string(UI_PAGE, user=session["user"], hub=HUB_URL)


@app.post("/api/start")
@logged_in
def start():
    body = {"user_options": {"flavor": "m1"}}
    # pass per-user credentials into the server environment here, e.g. a
    # short-lived storage token YOUR service minted for this user:
    # body["environment"] = {"S3_TOKEN": mint_storage_token(session["user"])}
    r = hub("POST", session["user"], json=body)
    return (r.json() if r.content else {}), r.status_code


@app.get("/api/status")
@logged_in
def status():
    r = hub("GET", session["user"])
    return (r.json() if r.content else {}), r.status_code


@app.post("/api/stop")
@logged_in
def stop():
    delete = request.args.get("delete_user", "false")
    r = hub("DELETE", session["user"], params={"delete_user": delete})
    return ({"stopped": r.status_code in (202, 204), "code": r.status_code}), r.status_code


UI_PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>my-service</title><style>
body{font-family:sans-serif;max-width:640px;margin:3rem auto}
pre{background:#f6f8fa;padding:1rem;border-radius:6px;min-height:8rem;overflow-x:auto}
.btn{display:inline-block;background:#f37726;color:#fff;padding:.5rem 1rem;border-radius:6px;border:0;font-size:1rem;cursor:pointer;text-decoration:none}
.btn.sec{background:#fff;color:#000;border:1px solid #ccc}
.row{display:flex;gap:.6rem;margin:.6rem 0;align-items:center}</style></head><body>
<h1>my-service</h1>
<p>Signed in as <b>{{ user }}</b> — the hub will know you only as
<code>service:my-service:{{ user }}</code>. Jupyter is invisible plumbing, not an account you manage.</p>
<div class="row">
  <button class="btn" onclick="act('/api/start','Start Jupyter')">Start Jupyter</button>
  <button class="btn sec" onclick="act('/api/status','Status')">Status</button>
  <button class="btn sec" onclick="act('/api/stop?delete_user=false','Stop')">Stop</button>
  <span id="pill" class="pill"></span>
</div>
<p id="open"></p>
<pre id="out">// responses from the Serviceuser API land here</pre>
<p><a href="/logout">log out</a> · hub: <code>{{ hub }}</code></p>
<script>
async function act(path,label){
  const out=document.getElementById('out'), open=document.getElementById('open');
  out.textContent=label+': waiting…';
  const r=await fetch(path,{method:path.startsWith('/api/stop')||path.startsWith('/api/start')?'POST':'GET'});
  const j=await r.json().catch(()=>({}));
  out.textContent='HTTP '+r.status+'\\n'+JSON.stringify(j,null,2);
  const pill=document.getElementById('pill'); pill.textContent=j.status||r.status;
  pill.className='pill '+(j.status==='running'?'ok':(j.status?'wait':''));
  open.innerHTML=j.next_url?'<a class="btn" href=\''+j.next_url+'\' target=_blank>Open JupyterLab →</a>':'';
}
</script></body></html>"""

LOGIN_PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>my-service login</title><style>
body{font-family:sans-serif;max-width:380px;margin:4rem auto}input{display:block;width:100%;padding:.5rem;margin:.3rem 0 1rem;border:1px solid #ccc;border-radius:6px;box-sizing:border-box}
button{background:#f37726;color:#fff;padding:.6rem 1rem;border:0;border-radius:6px;font-size:1rem;cursor:pointer}
.err{color:#b00}</style></head><body>
<h1>my-service</h1><p>Demo login — <i>your</i> authn goes here, the hub is not involved.</p>
{% if err %}<p class="err">{{ err }}</p>{% endif %}
<form method=post>
<label>username</label><input name=user required autofocus>
<label>password</label><input name=password type=password required>
<button>Sign in</button></form></body></html>"""


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT)
