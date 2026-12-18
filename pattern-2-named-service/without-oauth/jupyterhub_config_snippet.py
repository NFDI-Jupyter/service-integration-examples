# Registered as a *server service* in the hub's config.
# The hub proxies /services/demo-service/ -> url and forwards the user
# session cookie; the app verifies it (see app.py).  No OAuth client is
# used in this variant.
#
# Ask the Jupyter4NFDI team to add something equivalent to the hub config;
# you will receive the api token.  For your own local hub this snippet is
# complete.
c.JupyterHub.services = [
    {
        "name": "demo-service",
        # internal URL the hub proxies to; the app must NOT be reachable
        # from outside the hub's network:
        "url": "http://demo-service:8080",
        # pre-generated token for the service (scope 'cookies' + whatever
        # else you agreed on is granted automatically):
        "api_token": "use-a-real-random-token",
    },
]
