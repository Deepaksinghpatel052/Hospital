# Hospital Digital Suite – Interactive Sales Demo

A Django demo of a complete digital suite for a fictional mid-size Indian hospital
(**Nirvaha Multispeciality Hospital**, Hyderabad, 120 beds). It shows how the suite sits **on top of a hospital's existing HIS**:
website and online booking, OPD and tokens, live bed board, patient-enquiry CRM, management MIS, NABH tracker,
an AI WhatsApp assistant and automations, with a guided **Tour**.

> **Demo only.** All patients, doctors, phone numbers and figures are fictional. **Never load real patient data into this demo.**
> See `docs/PRIVACY_NOTES.md` for how a live deployment would handle patient data.

## 1. Setup (Windows, inside the project's venv)

```powershell
cd Hospital
python -m venv venv                       # already created
.\venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env                    # then set SECRET_KEY (a value is already generated in .env)
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py seed_demo      # about 30 seconds
.\venv\Scripts\python.exe manage.py runserver
```

Open **http://127.0.0.1:9006/demo/** (Demo Hub). The website is at http://127.0.0.1:9006/.

(macOS/Linux: use `venv/bin/python` instead of `.\venv\Scripts\python.exe`.)

## 2. Logins and the role switcher

Use the **role switcher** in the top bar – one click logs in as that role and opens its home screen. Or log in at `/login/`:

| Role | Username | Opens |
|---|---|---|
| Patient (website) | – (logged out) | Website `/` |
| Front desk | `frontdesk` | OPD board `/opd/` |
| Doctor | `doctor` (Dr. Arjun Rao) | Doctor queue `/opd/doctor/` |
| Management | `management` | MIS `/mis/` |
| Quality / NABH | `quality` | NABH tracker `/nabh/` |
| Marketing | `marketing` | CRM `/crm/` |
| Admin | `admin` | Demo Hub + Admin panel `/admin/` |

Password for all: **`demo12345`**

## 3. Useful URLs

| What | URL |
|---|---|
| Demo Hub | `/demo/` |
| Website / booking | `/`, `/book/` |
| OPD board · doctor queue · no-shows | `/opd/`, `/opd/doctor/`, `/opd/no-shows/` |
| Waiting-area token screen (open on a TV) | `/opd/tokens/` – List view by default; switch with the List / Cards buttons, or open `/opd/tokens/?view=card` |
| Bed board · admissions | `/beds/`, `/beds/admissions/` |
| CRM · follow-ups · source report | `/crm/`, `/crm/followups/`, `/crm/report/` |
| Automations | `/crm/automations/` |
| MIS · Import from HIS/Excel · TPA | `/mis/`, `/mis/import/`, `/mis/tpa/` |
| NABH readiness · documents · CAPA · indicators | `/nabh/`, `/nabh/documents/`, `/nabh/capa/`, `/nabh/indicators/` |
| WhatsApp assistant simulator | `/assistant/` |
| Knowledge base (admin) | `/assistant/knowledge/` |
| Admin panel | `/admin/` |

## 4. Before a meeting

```powershell
# Restore fresh data (also: the reset button in the top bar when you are Admin)
.\venv\Scripts\python.exe manage.py reset_demo

# Rebrand for the hospital you are meeting
.\venv\Scripts\python.exe manage.py brand_demo --name "Sunrise Hospital" --city "Pune" --beds 80 --phone "020-4000-0000" --emergency "020-4000-0108" --logo C:\path\logo.png --color "#7c3aed"
```

Rebranding can also be done in **Admin → Hospital settings** (name, logo, colours, contacts, NABH assessment date, partner name).
Note: `reset_demo` restores the default sample hospital – run `brand_demo` after it.

## 5. Real AI answers (optional)

The assistant works offline in **mock mode** (answers from the best-matching hospital document). For natural answers written by Claude, set in `.env`:

```
ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_MODEL=claude-sonnet-5-5
AI_MOCK=False
```

Restart the server. Claude only sees the retrieved hospital text; the safety rules (emergency reply, no medical advice) run before the model and apply in every mode.

## 6. Tests

```powershell
.\venv\Scripts\python.exe manage.py check
.\venv\Scripts\python.exe manage.py test core
```

## 7. Project layout

```
config/          settings, urls, demo_config.py (every app constant)
core/            HospitalSettings, roles/permissions, Demo Hub, audit log, seed/reset/brand commands, tests
hospital/        website, booking, OPD, tokens, doctor queue, beds & IPD
crm/             enquiry pipeline, call logs, message templates, automations
mis/             KPI calculations, charts, exceptions, HIS/Excel import, PDF summary
nabh/            chapters, checklists, evidence, documents, audits, CAPA, incidents, indicators, mock report
assistant/       chat engine (BM25 + optional Claude), WhatsApp simulator, knowledge base
templates/ static/   Bootstrap 5 + jQuery UI, tour engine (static/js/tour.js), tour steps (static/tour/tour_steps.json)
sample_data/     sample HIS exports for the live import demo (re-created by seed_demo)
docs/            DEMO_SCRIPT, MODULES, CONFIGURATION, PRIVACY_NOTES
```

Front-end libraries (Bootstrap, Bootstrap Icons, jQuery, Chart.js) load from a CDN, so the presenting laptop needs internet.

## 8. Run with Docker

The Docker image holds only Python and the packages. The code is mounted into the container, so a code
change needs only a restart. Uploads stay in the `MEDIA_DIR` folder on your computer, and the SQLite database
stays in `db.sqlite3` in the project folder. Rebuilding or removing the container never touches them.

```powershell
copy .env.example .env          # skip if you already have .env; check the Docker section in it
docker compose up -d --build    # first time: builds the image, migrates, loads demo data if the database is empty
docker compose logs -f app      # watch the start-up (Ctrl+C to stop watching)
```

Open **http://127.0.0.1:9006/demo/** (the port is `APP_DOCKER_PORT` in `.env`).

- `DEBUG=True` runs the Django dev server, which reloads on code changes. `DEBUG=False` runs Gunicorn; restart after code changes with `docker compose restart app`.
- Rebuild (`docker compose up -d --build`) only when `requirements.txt` / `requirements-server.txt` change.
- Commands inside the container: `docker compose exec app python manage.py reset_demo`
- Stop: `docker compose down` (your data stays).

## 9. Deploy on the server

The server's own Nginx serves `/static/` and `/media/` from the project folder and proxies everything else to
`127.0.0.1:<APP_DOCKER_PORT>`. Docker runs only the app.

1. **Get the code**
   ```bash
   cd /var/www/html/clientDemoProjects
   git clone https://github.com/Deepaksinghpatel052/Hospital.git hospital
   cd hospital
   ```
2. **Settings**: `cp .env.example .env` and edit it. Change at least:
   `SECRET_KEY` (new random value), `DEBUG=False`, `ALLOWED_HOSTS=<your domain>`,
   `CSRF_TRUSTED_ORIGINS=https://<your domain>`, `SERVE_FILES=False`, `SECURE_COOKIES=True`,
   `APP_DOCKER_PORT` (a port no other app on the server uses), and the email settings if you send email.
   Set `SECURE_HSTS_SECONDS` once HTTPS works.
3. **Start**
   ```bash
   docker compose up -d --build
   docker compose logs -f app
   curl -I http://127.0.0.1:9006/
   ```
4. **Nginx + HTTPS**: edit `deploy/nginx-app.conf` (domain, project folder, port), then follow the install
   commands at the top of that file (`cp` to sites-available, `ln -s`, `certbot certonly --webroot`,
   `nginx -t && systemctl reload nginx`).
5. **Backups**: `sh deploy/backup.sh` backs up `MEDIA_DIR` and the database to `backups/`. Add the daily
   line from `deploy/crontab.txt` with `crontab -e`.

**Update after a code change**

```bash
cd /var/www/html/clientDemoProjects/hospital
git pull
docker compose up -d && docker compose restart app   # migrate and collectstatic run on every start
# only when requirements changed:
docker compose up -d --build
```
(`docker compose up -d` alone does not restart a container whose settings did not change, hence the `restart`.)
