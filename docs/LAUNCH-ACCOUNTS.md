# Launching sign-in and the paid tier

Everything is built behind `ENABLE_ACCOUNTS` (backend) and `VITE_ACCOUNTS` (static site). Until both
are `true` the public app stores nothing and shows no sign-in. Secrets are typed by the owner
directly in the provider dashboards (Render, GitHub, Scaleway), never in git or chat.

## 1. Accounts to create (owner)

| Step | Where | Result |
|---|---|---|
| Postgres, region Frankfurt | Neon | connection string for `DATABASE_URL` (use the pooled string, `postgresql+psycopg://`) |
| Sending domain `performcompass.com` + DNS records (DNS only in Cloudflare) | Scaleway Transactional Email | verified domain |
| IAM application + API key limited to Transactional Email | Scaleway | secret key for `MAIL_API_KEY`, project id for `MAIL_PROJECT_ID` |
| Publish the OAuth app (Audience, Publish app) | Google Cloud, project `perform-compass` | anyone can sign in, not only test users |
| `privacy@performcompass.com` | Zoho | already live |

## 2. Render settings

Backend service (Frankfurt, Starter):

- `DATABASE_URL`, `SECRET_KEY` (32+ random characters), `MAIL_PROVIDER=scaleway`, `MAIL_API_KEY`,
  `MAIL_PROJECT_ID`, `MAIL_FROM`, `GOOGLE_CLIENT_ID`, `FRONTEND_URL=https://performcompass.com`
- `CORS_ORIGINS=https://performcompass.com,https://www.performcompass.com` (exact origins, no `*`)
- Pre-deploy command: `alembic upgrade head` (runs migrations before the new version starts)
- Do not set `ENABLE_ACCOUNTS=true` yet.

Static site: `VITE_GOOGLE_CLIENT_ID` (public id). Do not set `VITE_ACCOUNTS=true` yet.

The app refuses to start with `ENABLE_ACCOUNTS=true` if the mail provider is the stub, the mail key is
empty or `SECRET_KEY` is weak, so a half-configured launch fails loudly instead of silently.

## 3. Before switching on

1. Run the migrations against Neon: Render shell, `alembic upgrade head`. The first migration
   refuses to drop legacy tables that contain rows.
2. Weekly backups: run `age-keygen -o backup-key.txt` on your own computer, keep that file in your
   password manager, and put only the `age1...` public key line into `ops/backup-recipients.txt`.
   Add the secret `BACKUP_DATABASE_URL` (plain `postgresql://` Neon URL) in GitHub, Settings,
   Secrets and variables, Actions. Run the Backup workflow once by hand.
   Restore test: `age -d -i backup-key.txt db.dump.age > db.dump` then `pg_restore -d <empty db> db.dump`.
3. Smoke test: set the repository variables `SMOKE_URL` (`https://performcompass.com`) and, because
   the API is a separate host, `SMOKE_API_URL` (`https://api.performcompass.com`), or run the Smoke
   workflow with those inputs. It checks the site, `/api/health/db`, refused anonymous access and,
   in a real browser, the home page, deep links (SPA rewrite) and site-to-API CORS. It is read-only
   and blocks analytics, so the nightly run creates no data and no visits. The signed-in flow (sign in, save, delete) runs only on a staging server started with
   `APP_ENV=test`, which exposes a test mail outbox. Never set `APP_ENV=test` in production.
4. Open the live-model eval cases that were deferred (company profile and growth suggestions) with a
   real LLM key.
5. Review `docs/compliance/` and the Privacy page text once more, in particular the controller line.

## 4. Switch on (owner sign-off)

1. Backend: `ENABLE_ACCOUNTS=true`, deploy, check `/api/health/db`.
2. Static site: `VITE_ACCOUNTS=true`, redeploy (build-time variable).
3. Sign in yourself with Google and with an email link; give yourself the paid plan:
   `python -m app.admin set-plan you@example.com paid` (Render shell).
4. Run the Smoke workflow against production.

## 5. Goal reminders (optional, after accounts are live)

Paid users can opt in to reminder emails (set goals, monthly check-in, review season). Everything
is off until you do these steps, and none of them costs money.

1. Invent a long random token yourself (for example `openssl rand -hex 32`) and enter it in two
   places, never in git or chat: Render, backend service, `REMINDERS_TOKEN`; and GitHub, Settings,
   Secrets and variables, Actions, secret `REMINDERS_TOKEN`.
2. Check that `MAIL_API_KEY`, `MAIL_PROJECT_ID` and `MAIL_FROM` are set on the backend (the same
   mail setup that sends sign-in links). Optional: repository variable `API_URL` if the API is not
   at `https://api.performcompass.com`.
3. Set `ENABLE_REMINDERS=true` on the backend and deploy. Alembic migration 0005 runs in pre-deploy.
4. Opt in yourself on the Growth page (paid plan), then run the Reminders workflow once by hand
   (Actions, Reminders, Run workflow). It only sends what is due that day, so a first real mail may
   not arrive until a month boundary. To see a mail sooner, check the run summary, or ask for a
   one-off test mail before inviting users.
5. The workflow runs daily at 07:00 UTC. Turn reminders off for everyone by setting
   `ENABLE_REMINDERS=false` (the Growth card disappears and the endpoint returns 404).

Check in Scaleway that the first mail has SPF/DKIM pass and the `List-Unsubscribe` header
(the API sends it as `additional_headers`; confirm once on a real mail).

## 6. Roll back

Set `VITE_ACCOUNTS=false` and redeploy the static site (sign-in disappears), then
`ENABLE_ACCOUNTS=false` on the backend. Data stays in Neon; the free tier works exactly as before.
