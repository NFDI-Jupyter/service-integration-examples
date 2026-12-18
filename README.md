# Jupyter4NFDI integration examples

Minimal, documented examples for the three service-provider integration
patterns of [Jupyter4NFDI](https://nfdi-jupyter.de)
([pattern documentation](https://nfdi-jupyter.de/docs/serviceproviders/patterns/)).
Every pattern is one directory containing a tiny implementation **and** an
`index.html` that explains it — the whole repo is also a GitHub Pages site.

| Pattern | What you get | Where |
|---------|--------------|-------|
| [1 · Share links](pattern-1-share-link/index.html) | Static "dataset page" with an *Open in Jupyter4NFDI* button (`/hub/share/<id>`) — the page itself is the live demo | hosted: `/pattern-1-share-link/` |
| [2 · Named service](pattern-2-named-service/index.html) | Two Flask apps in the spirit of *fairjupyter*: proxied **login-only, no per-user identity** (`without-oauth/`) and **OAuth2 / OIDC client** against the hub (`with-oauth/`) | code + docs; run locally |
| [3 · Serviceuser API](pattern-3-serviceuser-api/index.html) | Web app that provisions & manages `service:<svc>:<user>` hub accounts for its logged-in users and starts their Jupyter servers | code + docs; run locally |

All examples point at the **staging hub** (`https://hub-staging.nfdi-jupyter.de`)
by default; production is `https://hub.nfdi-jupyter.de`.

## GitHub Pages

Plain static HTML, relative links, no build:
*Settings → Pages → Deploy from a branch → `main` / root*.
Pattern 2/3 *backends* are Flask apps and cannot run on Pages — their pages
contain the exact run commands (one `venv + python app.py` each).

## What you need from the Jupyter4NFDI team

Nothing for pattern 1. Patterns 2 and 3 need a **service registration**
(name, OAuth client and/or API token with the right scopes) — see
[support](https://nfdi-jupyter.de/docs/support/).

## Layout

```
index.html                     site front page
assets/style.css               shared styling
pattern-1-share-link/          static demo + docs
pattern-2-named-service/
  index.html                   docs comparing both variants
  without-oauth/               app.py · requirements.txt · hub config snippet
  with-oauth/                  app.py · requirements.txt
pattern-3-serviceuser-api/     index.html · app.py · requirements.txt
```

Part of the Jupyter4NFDI docs effort; funded by DFG as part of NFDI (grant 521453681).
