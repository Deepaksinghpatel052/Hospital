# Configuration – where every variable lives

There are three places. Nothing else holds settings.

## 1. `.env` (secrets and per-machine values) – copy from `.env.example`

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | generated | Django secret key. Keep private. |
| `DEBUG` | `True` | Django debug mode. Use `False` if shown on a public URL. |
| `ALLOWED_HOSTS` | `127.0.0.1,localhost` | Comma-separated host names. |
| `TIME_ZONE` | `Asia/Kolkata` | All times are IST. |
| `DEMO_MODE` | `True` | Enables the role switcher and the Reset button. |
| `ANTHROPIC_API_KEY` | empty | Optional. Enables real AI answers. |
| `ANTHROPIC_MODEL` | `claude-sonnet-5-5` | Model used for AI answers. |
| `AI_MOCK` | `True` | `True` = offline answers from the knowledge base. Forced on when no key is set. |
| `PRESENTER_WHATSAPP` | `919800000000` | Your WhatsApp number (with country code) for "I'm interested" on locked features. |
| `PARTNER_NAME` | empty | If set, pages show "Delivered by …" (can also be set in Hospital settings). |

## 2. `config/demo_config.py` (app constants, one file)

| Constant | Purpose |
|---|---|
| `HOSPITAL_DEFAULTS` | Seed values for Hospital settings (name, city, phones, colours, timings, NABH status). |
| `DEPARTMENTS`, `WARDS` | Departments with icons; wards with bed counts and daily rates. |
| `INSURANCE_PARTNERS` | Placeholder insurer / TPA / scheme names. |
| `MODULES` | Module list: label, icon, URL, roles allowed, one-line description, problem solved. Drives menus, Demo Hub and permissions. |
| `ROLES`, `DEMO_PASSWORD` | Demo roles, usernames and the shared password. |
| `LOCKED_FEATURES` | "Full version" features shown with a lock. |
| `TOUR_STEPS_FILE` | Path (under `static/`) of the tour steps JSON. |
| `PAGINATION`, `SLOT_MINUTES_DEFAULT` | Lists and default slot length. |
| `KPI_TARGETS` | Targets for occupancy, no-show %, average stay and conversion. |
| `WARD_ALERT_OCCUPANCY`, `TPA_CLAIM_AGEING_DAYS`, `DOCTOR_NO_SHOW_ALERT_PCT` | Thresholds for the MIS exceptions panel. |
| `DOC_REVIEW_ALERT_DAYS` | Days before a document's review date when alerts start. |
| `REMINDER_TIMINGS` | Reminder timings used by automations. |
| `UPLOAD_MAX_MB`, `UPLOAD_ALLOWED_EXT`, `IMPORT_ALLOWED_EXT` | Upload validation. |
| `AI_TOP_K`, `EMERGENCY_KEYWORDS`, `MEDICAL_ADVICE_KEYWORDS` | Assistant retrieval size and safety word lists. |
| `QUALITY_INDICATORS` | Indicator names, units, targets (seeded into the NABH module). |
| `NABH_CHAPTERS` | Chapter list (5th edition structure) – seeded; editable in Admin. |
| `STATUS_COLORS` | Shared status palette. |

All of these are available in templates as `CFG` (context processor `core.context_processors.demo`).

## 3. `HospitalSettings` (database, editable in Admin → Hospital settings)

Name, logo, tagline, city, address, phone, emergency number, WhatsApp, email, bed count, departments text, brand colours,
NABH status text, OPD timings, visiting hours, partner name, NABH assessment date. Every page reads branding from here
(as `H` in templates). Also set by `python manage.py brand_demo`.

Other runtime switches in Admin: **Module switches** (turn a module off), **Message templates** (automation on/off and text),
**Knowledge documents**, **NABH chapters and indicators**, **Import mappings**.
