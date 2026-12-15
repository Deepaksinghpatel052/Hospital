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

Open **http://127.0.0.1:8000/demo/** (Demo Hub). The website is at http://127.0.0.1:8000/.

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
