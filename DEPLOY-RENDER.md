# Deploy gmail-forwarder on Render (from GitHub)

This app is a **background worker** (always-on process), not a website. On Render, create a **Background Worker**, not a Web Service.

## Before you push to GitHub

1. **Never commit secrets**
   - `.env` is in `.gitignore` — keep it that way
   - Do not commit App Passwords or `data/db.sqlite3`

2. **Push only project files**
   ```bash
   git init
   git add .
   git commit -m "Gmail forwarder"
   git branch -M main
   git remote add origin https://github.com/YOUR_USER/gmail-forwarder.git
   git push -u origin main
   ```

3. **Gmail setup** (both accounts)
   - [App Passwords](https://myaccount.google.com/apppasswords) (2-Step Verification required)
   - Enable **IMAP** on the **source** account

---

## Create Render service

1. Go to [render.com](https://render.com) → **New** → **Blueprint** (if repo has `render.yaml`)  
   **or** **New** → **Background Worker** → connect GitHub repo.

2. Settings:

   | Field | Value |
   |--------|--------|
   | **Name** | `gmail-forwarder` |
   | **Region** | Closest to you |
   | **Branch** | `main` |
   | **Root directory** | `.` (or subfolder if repo is nested) |
   | **Runtime** | Python 3 |
   | **Build command** | `pip install -r requirements.txt` |
   | **Start command** | `python manage.py migrate --noinput && python manage.py run_forwarder` |

3. **Instance type**: Worker must stay running → use a paid plan if free worker sleeps (check current Render pricing).

---

## Environment variables (Render Dashboard → Environment)

Set these in the UI (same names as `.env`):

| Key | Example / notes |
|-----|------------------|
| `SECRET_KEY` | Long random string (Render can auto-generate) |
| `DEBUG` | `false` |
| `SOURCE_EMAIL` | Source Gmail address |
| `SOURCE_APP_PASSWORD` | 16-char app password (spaces OK) |
| `DEST_EMAIL` | Destination Gmail address |
| `DEST_APP_PASSWORD` | Destination app password |
| `FORWARD_EXISTING_ON_START` | **`false`** (important on Render) |
| `ENABLE_IDLE` | `false` |
| `POLL_INTERVAL_SEC` | `30` |
| `FORWARD_DELAY_SEC` | `1` |
| `LOG_LEVEL` | `INFO` |
| `DB_PATH` | `data/db.sqlite3` |

Optional: copy other keys from `.env.example` if you use them.

**Do not** upload a `.env` file to Render — use Environment variables only.

---

## SQLite / data persistence (important)

Render’s filesystem is **ephemeral** by default:

- On **redeploy** or **restart**, `data/db.sqlite3` may be **wiped**
- Effect: the app may **re-forward old emails** if `FORWARD_EXISTING_ON_START=true`

**Recommended for Render:**

1. Set `FORWARD_EXISTING_ON_START=false` (only forward **new** mail after deploy).
2. Optional: attach a [Render Disk](https://render.com/docs/disks) mounted at `/app/data` (paid) so SQLite survives restarts.

---

## Deploy flow

```text
GitHub push → Render auto-build → pip install → migrate → run_forwarder runs 24/7
```

1. Push to `main`
2. Render builds and starts the worker
3. Open **Logs** in Render — you should see:
   - `SMTP verified`
   - `IMAP connected`
   - `Account runner ready`

If build fails: check Python version (`PYTHON_VERSION=3.12.0` in env).

---

## What NOT to use on Render

| Wrong | Right |
|-------|--------|
| Web Service | **Background Worker** |
| `gunicorn` / `runserver` | `python manage.py run_forwarder` |
| Committing `.env` | Dashboard environment variables |
| `FORWARD_EXISTING_ON_START=true` on every deploy | `false` for production |

---

## Docker on Render (alternative)

You can use **Docker** instead of native Python:

- **Dockerfile** is already in the repo
- Start command in Dockerfile: `migrate` + `run_forwarder`
- Still use **Background Worker** service type

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| Worker exits immediately | Check logs; usually missing env vars or bad app password |
| `No accounts configured` | Set all four email/password env vars |
| Duplicate emails after redeploy | Set `FORWARD_EXISTING_ON_START=false`; add persistent disk |
| Gmail rate limit | Increase `FORWARD_DELAY_SEC` to `2` |
| Auth failed | Regenerate app passwords; enable IMAP on source |

---

## Quick checklist

- [ ] Repo on GitHub, no `.env` in repo
- [ ] Render **Background Worker** connected to repo
- [ ] All env vars set in Render dashboard
- [ ] `FORWARD_EXISTING_ON_START=false`
- [ ] Logs show `Account runner ready`
- [ ] Send test email to source inbox → appears on destination
