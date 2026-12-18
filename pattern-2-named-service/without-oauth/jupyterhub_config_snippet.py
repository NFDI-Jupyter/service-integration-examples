# Registered as a *server service* in the hub's config.
# The hub proxies /services/demo-service/ -> url straight to your app;
# your app runs the hub-login round-trip itself (see app.py).  No OAuth
# client and no user identity is involved in this variant.
#
# Ask the Jupyter4NFDI team to add something equivalent to the hub config;
# you will receive the api token (for the hub API, e.g. the bearer whoami
# endpoint).  For your own local hub this snippet is complete.
c.JupyterHub.services = [
    {
        "name": "demo-service",
        # internal URL the hub proxies to; keep it off the public network:
        "url": "http://demo-service:8080",
        # pre-generated service API token:
        "api_token": "use-a-real-random-token",
    },
]
