# Gmail Email Forwarder (Django)

Django service that forwards **all** emails from a source Gmail inbox to a destination Gmail account.

| Feature | Details |
|---------|---------|
| Old emails | Full inbox sync on startup |
| New emails | IMAP **IDLE** (real-time) + poll every **60s** (backup) |
| Duplicates | Local SQLite `Message-ID` tracking (`data/db.sqlite3`) |
| Content | Subject, sender, HTML, plain text, attachments |

**Source:** ritikcursor9@gmail.com → **Destination:** ritiksahoo133@gmail.com

## Prerequisites

1. [Gmail App Passwords](https://myaccount.google.com/apppasswords) on **both** accounts (2-Step Verification required).
2. Enable **IMAP** on the source Gmail account.
3. Python 3.11+

## Quick start

```bash
cd gmail-forwarder
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # Windows
# cp .env.example .env   # macOS/Linux
```

Edit `.env` with your app passwords, then:

```bash
python manage.py migrate
python manage.py run_forwarder
```

The process runs until you press `Ctrl+C`.

## One-command run (Linux / server)

```bash
cd gmail-forwarder
chmod +x run.sh
cp .env.example .env   # first time only — then edit App Passwords
./run.sh               # setup + run in foreground
```

| Command | What it does |
|---------|----------------|
| `./run.sh` | Install deps, migrate, check Gmail, run forwarder (foreground) |
| `./run.sh setup` | Install + migrate + check only |
| `./run.sh start` | Run in background (`logs/service.log`) |
| `./run.sh stop` | Stop background forwarder |
| `./run.sh status` | Show if running |
| `./run.sh restart` | Stop and start again |

**Windows:** use `start.bat` or `run-forwarder.bat` instead.

## Project structure

```
config/                 # Django settings
forwarder/
  models.py             # ProcessedMessage (Message-ID store)
  services/             # IMAP, SMTP, forwarder, filters
  management/commands/
    run_forwarder.py    # Continuous background worker
logs/                   # forwarded.log, failed.log, skipped.log
data/db.sqlite3         # Local SQLite (processed Message-IDs)
config/filter-rules.json
scripts/filter_emails.py
```

## Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `SOURCE_EMAIL` | — | Source Gmail |
| `SOURCE_APP_PASSWORD` | — | Source app password |
| `DEST_EMAIL` | — | Destination Gmail |
| `DEST_APP_PASSWORD` | — | Destination app password |
| `ENABLE_IDLE` | `true` | Real-time IMAP IDLE |
| `FORWARD_EXISTING_ON_START` | `true` | Sync existing inbox |
| `POLL_INTERVAL_SEC` | `60` | Backup poll interval |
| `SYNC_BATCH_SIZE` | `25` | Historical sync batch size |
| `FORWARD_DELAY_SEC` | `0.5` | Delay between sends |
| `LOG_LEVEL` | `INFO` | Logging level |

## Logs

| File | Purpose |
|------|---------|
| `logs/combined.log` | All events |
| `logs/forwarded.log` | Successful forwards |
| `logs/failed.log` | Errors |
| `logs/skipped.log` | Duplicates / filtered |

## Optional filters

Edit `config/filter-rules.json` and set `"enabled": true`.

Test with:

```bash
python scripts/filter_emails.py sample.eml
```

## Deploy on Render (GitHub)

1. Push repo to GitHub (never commit `.env`).
2. On [Render](https://render.com): **New → Background Worker** (not Web Service).
3. Connect repo; set **Build**: `pip install -r requirements.txt`  
   **Start**: `python manage.py migrate --noinput && python manage.py run_forwarder`
4. Add environment variables from `.env.example` in the Render dashboard.
5. Set `FORWARD_EXISTING_ON_START=false` for production.

Full guide: [DEPLOY-RENDER.md](DEPLOY-RENDER.md) · Blueprint: [render.yaml](render.yaml)

## Docker

```bash
docker compose up -d --build
docker compose logs -f
```

## Run in background (Windows)

```powershell
pip install supervisor
# Or use nssm / Task Scheduler to run:
# python manage.py run_forwarder
```

## Run in background (Linux / PM2)

```bash
pip install pm2
pm2 start "python manage.py run_forwarder" --name gmail-forwarder
pm2 save
```

## Local SQLite database

All forwarded Message-IDs are stored in a **local SQLite file** (no cloud DB needed):

| Item | Location |
|------|----------|
| Database file | `data/db.sqlite3` |
| Table | `forwarder_processedmessage` |
| Config | `DB_PATH=data/db.sqlite3` in `.env` |

Create / update tables:

```bash
python manage.py migrate
```

Inspect in Django shell:

```bash
python manage.py shell
```

```python
from forwarder.models import ProcessedMessage
ProcessedMessage.objects.count()
```

View with any SQLite browser (optional): [DB Browser for SQLite](https://sqlitebrowser.org/) → open `data/db.sqlite3`.

## Security

- Never commit `.env` or app passwords.
- Use a strong `SECRET_KEY` in production.

## Troubleshooting

| Problem | Solution |
|---------|----------|
| Invalid credentials | Regenerate app password; check 2FA |
| IMAP disabled | Enable IMAP in Gmail settings (source) |
| Rate limits | Increase `FORWARD_DELAY_SEC` to `2` |
| `No accounts configured` | Fill in `.env` before `run_forwarder` |

## License

MIT
