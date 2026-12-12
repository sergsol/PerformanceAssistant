# Visitor analytics (optional, cookieless)

The frontend can load an Umami-compatible script. It is **off** unless both vars are set on the
**static site** (build-time, so redeploy after changing them):

| Var | Example |
| --- | --- |
| `VITE_ANALYTICS_SRC` | `https://cloud.umami.is/script.js` |
| `VITE_ANALYTICS_ID` | website ID from the Umami dashboard (not a secret, it is public in the page) |
| `VITE_ANALYTICS_DOMAINS` | `topperformer.onrender.com` (ignores localhost/other hosts) |
| `VITE_ANALYTICS_PROVIDER` | optional display name for the Privacy page |

Setup: create a free account at umami.is, add a website for `topperformer.onrender.com`, copy the
website ID, set the vars on Render, redeploy. Dashboard (login required, private to the account):
https://cloud.umami.is . Shows visits, countries, referrers (LinkedIn etc.) and the custom event
`assessment_completed` (event name + role key only, never any text).

Privacy: no cookies, no local storage, Do Not Track honoured, no user input ever passed.
The Privacy and Home pages switch wording automatically when enabled.
Server-side usage (requests, LLM cost) stays in `/api/metrics` with `METRICS_TOKEN`; see OBSERVABILITY.md.
