# Prompt for Claude Code: Hospital Digital Suite — Interactive Sales Demo (Django)

Copy everything below this line into Claude Code, inside a new empty folder (for example `hospital-suite-demo`).

---

You are a senior Django developer, healthcare-product designer and sales-demo specialist. Build an **interactive demo** of a complete digital suite for **one mid-size Indian hospital** (a fictional sample hospital). I (DEVNIXPLUS) will show it on video calls to hospital consultants and hospital owners in India. The audience thinks like operators: they care about **accreditation (NABH), occupancy, collections, fewer no-shows and less front-desk load**, not code.

The demo must:
- show every module working end to end with realistic sample data,
- be **easy to understand in a few seconds per screen**, interactive and simple to use,
- have a **Tour** button in the header that walks a client through the whole system step by step,
- make clear that we **build on top of the hospital's existing HIS**, not replace it.

**This is a demo, not a production hospital system.** All patients, doctors and numbers are fictional.

**Language: English only.** All UI text, labels, messages, WhatsApp templates, tour steps, PDFs, sample data and docs are in clear, simple English. Do not add a language switcher.

## 1. Tech stack (strict)

- Python 3.11+, **Django 5.x**, **SQLite** (local database)
- Frontend: Django templates, **HTML5, CSS3, JavaScript, AJAX** (with **jQuery** for AJAX and interactions), **Bootstrap 5**, Bootstrap Icons, **Chart.js** for charts
- Packages (only these unless truly needed): `django-environ`, `openpyxl` (Excel import/export), `Pillow`, `xhtml2pdf` (PDF reports), `bleach`, `anthropic` (optional real AI answers), `rank-bm25` (AI knowledge search)
- **Virtual environment inside the project** (`venv/`); install and run everything inside it. Pinned `requirements.txt`.

## 2. One place for every variable

- **`.env`** (+ `.env.example`): `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `TIME_ZONE=Asia/Kolkata`, `DEMO_MODE=True`, `ANTHROPIC_API_KEY` (optional), `ANTHROPIC_MODEL=claude-sonnet-5-5`, `AI_MOCK=True`, `PRESENTER_WHATSAPP`, `PARTNER_NAME` (optional, shown as "Delivered by …" when set).
- **`config/demo_config.py`**: the single file for every app-level constant (hospital defaults, brand colours, module on/off flags, locked features list, tour steps file path, pagination, KPI targets, slot length, reminder timings, upload limits). Exposed to all templates through one context processor.
- **`HospitalSettings`** model (editable in the Admin panel, seeded from config): hospital name, logo, tagline, city, address, phone, emergency number, WhatsApp, email, bed count, departments, colours, NABH status text, partner name. Every page reads branding from here so the demo can be **rebranded for any hospital in two minutes**.
- `docs/CONFIGURATION.md` lists every variable and where it lives.

## 3. The sample hospital

- Name: **"Nirvaha Multispeciality Hospital"** (fictional), Hyderabad, **120 beds**, 24×7 emergency, departments: General Medicine, Cardiology, Orthopaedics, Obstetrics & Gynaecology, Paediatrics, General Surgery, ENT, Dermatology, Nephrology, Emergency & Critical Care. Wards: General, Semi-private, Private, ICU, NICU.
- 18 doctors with photos (placeholders or royalty-free), qualifications, OPD days and timings, consultation slot length.
- Every page shows a small "Sample hospital — demo data" badge. Do not use the name, logo or photos of any real hospital.
- Command `python manage.py brand_demo --name "..." --city "..." --beds 80 --logo path --phone "..."` rebrands the whole demo for a specific hospital before a meeting.

## 4. Header: Tour, roles and modules (on every page)

Top bar (fixed), visible in demo mode:
- **Tour** button (prominent): starts a guided tour (section 12).
- **Role switcher**: Patient (website) · Front desk · Doctor · Management · Quality / NABH · Marketing · Admin. Switching role logs in as that demo user and opens their home screen, so I can jump between views on a call without typing passwords.
- **Modules** menu: Website · Appointments & OPD · Beds & IPD · Patient CRM · Management MIS · NABH Tracker · AI WhatsApp Assistant · Automations · Admin panel.
- **Explain mode** toggle: when on, small "i" badges appear on key features; hovering/tapping shows one sentence on the benefit ("Reminders cut no-shows by reaching the patient the evening before"). Benefits are written as plain explanations, never as invented statistics.
- **Reset demo** (presenter only): restores the seed data.

## 5. Demo Hub (home page in demo mode, `/demo/`)

A clean launch page with one card per module: icon, module name, one line on what it does, the problem it solves, and an "Open" button that switches to the right role and opens the module. A banner at the top: "Built on top of your existing HIS: we add the patient-facing, management and quality layers." A "Start the tour" button.

## 6. Module: Hospital website (Patient role)

Premium, trustworthy, calm design (white space, clear typography, one confident healthcare colour, large tap targets); mobile-first and fast.
- **Home:** hero with emergency number always visible, "Book an appointment" and "Call / WhatsApp"; departments; find a doctor; health packages; facilities; insurance/TPA partners (placeholder names); sample patient reviews marked "Sample"; location and timings.
- **Departments** and **doctor profiles** (qualifications, OPD days, next available slot, "Book with this doctor").
- **Find a doctor** with filters (department, day, language, gender).
- **Online appointment booking:** department → doctor → date → free slot (only real free slots from the doctor's schedule; no double booking) → patient details (name, mobile, age, gender, new/returning) → confirmation with an appointment ID and token time, "Add to calendar" (.ics), and a **WhatsApp confirmation preview** (`wa.me` link with the pre-filled message). The booking appears instantly in the Front desk queue.
- **Health packages** (e.g. Full body check, Cardiac check, Women's wellness) with inclusions and "Enquire / Book".
- **Enquiry form** and **call-back request** → create a lead in the Patient CRM.
- **AI assistant** chat widget (section 11) on every page.
- SEO basics: unique titles/descriptions, Hospital/MedicalOrganization and Physician schema, sitemap.

## 7. Module: Appointments & OPD (Front desk and Doctor roles)

Front desk (built to work alongside the HIS; registration here is lightweight):
- **Today's OPD board:** appointments by doctor with status (Booked → Arrived → In consultation → Completed / No-show / Cancelled), walk-ins, and one-click status changes (AJAX).
- **Quick registration:** patient name, mobile, age/gender, generates a demo UHID; duplicate check by mobile.
- **Token system:** issue tokens per doctor; a full-screen **token display page** for the waiting-area TV that auto-refreshes (AJAX polling) and shows "Now serving" per doctor.
- **Reschedule/cancel** with a WhatsApp message preview to the patient.
- **No-show list** with one-click "Send rebooking message" preview.

Doctor:
- **My queue today**, call next patient, mark consultation done, add a short visit note and follow-up date (creates a follow-up reminder). Make clear in the UI that clinical records stay in the HIS/EMR.

## 8. Module: Beds & IPD (Front desk / Management)

- **Bed board:** visual grid by ward and floor; each bed shows Vacant / Occupied / Reserved / Cleaning / Blocked, with colours and a legend. Click a bed to admit (link to a patient), transfer, mark for cleaning, or discharge (AJAX).
- Admissions and discharges list with expected discharge dates, length of stay, payer type (cash, insurance/TPA, government scheme).
- Occupancy figures here feed the MIS live.
- Note in the UI: "In a live setup, bed status can be synced from your HIS."

## 9. Module: Patient enquiry CRM (Marketing / Front desk)

- Leads from the website, AI assistant, call-backs, phone, walk-in, health camps, referrals (doctor/corporate).
- Pipeline (Kanban with drag and drop): New → Contacted → Appointment booked → Visited → Admitted/Package taken → Lost.
- Lead detail: enquiry for (department, doctor, package, surgery), source, follow-up date, call log with outcomes, notes, Call/WhatsApp buttons with templates.
- Campaign/source report: enquiries, appointments and conversions per source and per health camp.
- Follow-ups due today and overdue.

## 10. Module: Management MIS dashboard (Management role)

The owner's view of the hospital on one screen, **mobile-first** (the owner will open it on a phone):
- Date filter (today, yesterday, this week, this month, custom) and department filter.
- **KPI tiles:** OPD visits (new vs follow-up), IPD admissions, discharges, bed occupancy %, average length of stay, collections (cash / insurance-TPA / scheme), outstanding TPA claims, appointment no-show %, online vs walk-in bookings, enquiries and conversion.
- **Charts:** OPD trend by day, department-wise OPD and revenue, doctor-wise OPD, occupancy trend by ward, collections by payer, top referral sources.
- **Exceptions panel:** wards above 90% occupancy, doctors with high no-shows, TPA claims older than N days (N from config), NABH items overdue.
- **Data from the HIS:** an **Import from HIS/Excel** page: upload CSV/XLSX exports (OPD register, IPD register, collections), map columns once (mapping saved per report type), preview with validation, import; the dashboard updates. Include sample export files in `sample_data/` so I can show the import live.
- **Daily summary:** a "Today's summary" card and a generated PDF report; a WhatsApp/email preview of the morning summary for the owner (no real sending).
- Every KPI shows how it is calculated in a small "i" tooltip.

## 11. Module: NABH compliance tracker (Quality role)

The quality team's workspace for accreditation readiness. Use the chapter structure of NABH hospital standards (5th edition): **AAC** (Access, Assessment and Continuity of Care), **COP** (Care of Patients), **MOM** (Management of Medication), **PRE** (Patient Rights and Education), **HIC** (Hospital Infection Control), **PSQ** (Patient Safety and Quality Improvement), **ROM** (Responsibilities of Management), **FMS** (Facility Management and Safety), **HRM** (Human Resource Management), **IMS** (Information Management System). Make the chapter list editable, so it can follow the edition the hospital is assessed against.

- **Readiness dashboard:** overall readiness %, a bar per chapter (compliant / partially / not compliant / not started), countdown to the assessment date, overdue items, owner-wise pending work.
- **Checklists:** per chapter, a list of requirements with owner (department/person), status, due date, comments and **evidence uploads** (documents/photos). Seed with short **illustrative requirement summaries written by you**; do not copy official NABH standard text. Add an "Import checklist from Excel" option so the hospital or consultant can load their licensed standards.
- **Document control:** policies, SOPs and forms with document number, version, department, owner, approval status, effective date, **next review date** (alerts before expiry), version history and a "currently valid" flag.
- **Internal audits:** audit schedule, auditor, area, checklist, findings with severity.
- **CAPA:** corrective and preventive actions linked to audit findings or incidents, with owner, due date, status and closure evidence.
- **Incident reporting:** simple form (type, location, severity, description), investigation, linked CAPA.
- **Quality indicators:** monthly entry and trend charts for a configurable list of indicators (e.g. hand-hygiene compliance, patient falls, medication errors, re-admissions within 30 days, patient feedback score), with targets from config.
- **Mock assessment report:** one-click PDF of readiness by chapter, open gaps, overdue documents and open CAPAs.
- A small note in the UI: "Supports your NABH preparation; accreditation decisions are made by NABH."

## 12. Module: AI WhatsApp assistant (and website chat)

- A **WhatsApp-style chat simulator** page (phone frame) plus the website widget, both using the same engine.
- Answers common patient questions **only from the hospital's knowledge base**: OPD timings, doctor availability, departments, packages and their inclusions, insurance/TPA accepted, visiting hours, directions, documents to bring.
- **Books an appointment through the chat:** asks department/doctor, date, picks a free slot, takes name and mobile, and creates a real booking in the OPD module (visible in the Front desk queue).
- **Hands over to staff** ("Talk to the front desk"), creating a CRM lead with the chat attached.
- **Safety rules (strict):** no diagnosis, no medicine or dosage advice, no medical opinions. Any message suggesting an emergency (chest pain, breathlessness, heavy bleeding, unconsciousness, etc.) gets an immediate reply with the hospital's emergency number and "call 108", then a handover. These rules apply in mock mode too.
- Implementation: knowledge documents (seeded from departments, doctors, packages, FAQs, policies) chunked and searched with **BM25** (`rank-bm25`); answers written by **Anthropic Claude** (`anthropic` SDK, key in `.env`) using only the retrieved text, with sources shown; **mock mode** (`AI_MOCK=True` or no key) answers from the top retrieved chunk so the demo works offline. Model output is shown as escaped text (sanitized with `bleach`), never executed. Chat logs visible in Admin.
- A **knowledge base** page in Admin: add/edit FAQs, upload text/PDF, re-index, and a "Test a question" box showing the retrieved passages.

## 13. Module: Automations (simulated)

An Automations page with on/off switches and editable message templates, showing WhatsApp-style previews and an automation log. Working in the demo (simulated, not really sent):
- appointment confirmation; reminder the evening before; "doctor running late" broadcast to today's patients of a doctor; no-show rebooking message; post-visit follow-up reminder; post-discharge check-in after 2 days; feedback request after a visit; health-package birthday/annual check-up reminder; morning MIS summary to the owner; NABH document review due alert to the owner of the document.
- "Send via WhatsApp" opens a `wa.me` link with the message for a manual send.

## 14. Admin panel (Admin role)

Users and roles; hospital settings and branding; departments, doctors and OPD schedules (with leaves/holidays that block slots); wards and beds; health packages; website content (pages, banners, FAQs, reviews); message templates; knowledge base; NABH chapter list and indicators; import mappings; **audit log** of every create/update/delete; module on/off switches.

## 15. Locked "full version" features

Shown with a lock icon in menus and the Demo Hub; clicking opens a short modal explaining the benefit and an "I'm interested" button (logs interest and opens WhatsApp to `PRESENTER_WHATSAPP` with a pre-filled message):
- Live HIS / LIS (lab) / PACS integration
- ABDM / ABHA integration
- Online payments for appointments and packages
- Teleconsultation (video)
- Pharmacy and inventory
- Insurance / TPA claim workflow
- WhatsApp Business API auto-send and two-way chatbot on the real number
- Patient mobile app
- Multi-branch / hospital group dashboard

## 16. Guided tour (header "Tour" button)

- A lightweight tour engine in jQuery (no heavy library): dimmed overlay, highlighted element, a step card with title, one or two sentences, step counter, **Back / Next / Skip**, and progress dots. It can move across pages (stores the current step in `sessionStorage`, switches role and page automatically, then continues).
- Tour steps are defined in one JSON file (`static/tour/tour_steps.json`, path in config), each with: page URL, role, CSS selector, title, text, and optional action (e.g. "open the booking modal").
- **Main tour (about 20 steps), following the patient and the money:**
  1. Demo Hub: what the suite is and that it sits on top of the HIS
  2. Website home: emergency number and booking always visible
  3. Patient books an appointment in three clicks
  4. WhatsApp confirmation preview
  5. Front desk sees the booking instantly; token issued
  6. Token display screen for the waiting area
  7. Doctor's queue and follow-up date
  8. Patient asks the AI assistant on WhatsApp and books a second appointment
  9. Emergency safety rule in action
  10. The enquiry becomes a CRM lead with a follow-up
  11. Bed board: admit a patient
  12. Management MIS: today's OPD, occupancy, collections update
  13. Import from HIS/Excel
  14. Exceptions panel
  15. NABH readiness by chapter
  16. Document control with review alerts
  17. Audit finding → CAPA
  18. Quality indicator trend
  19. Automations that reduce no-shows and front-desk calls
  20. Locked full-version features and how the suite grows
- **Short tours** from the Tour menu: "Website & booking (3 min)", "Management MIS (3 min)", "NABH tracker (3 min)", "AI assistant (2 min)", so I can show only what the client cares about.
- Works on laptop screen share and on mobile.

## 17. Demo data and reliability

- `python manage.py seed_demo`: hospital settings, 18 doctors with schedules, wards and 120 beds (about 75% occupied), 90 days of OPD and IPD history with realistic daily variation and department mix, collections by payer, TPA claims with ageing, 60 CRM leads across sources, NABH chapters with checklists at mixed statuses (overall readiness around 60–70%), 40 documents (some due for review), audits, CAPAs, incidents, 12 months of quality indicators, knowledge base documents, automation log, and sample review text marked "Sample". All names, phone numbers and data are fictional (use obviously fake numbers like 98XXXXXXXX formats).
- Demo users: `admin`, `frontdesk`, `doctor`, `management`, `quality`, `marketing` (password `demo12345`), used by the role switcher.
- `python manage.py reset_demo` restores everything (also the header button for Admin in demo mode).
- No dead links or empty pages. Every visible button works, shows a locked-feature modal, or shows a clear "Demo" message.

## 18. Ease of use and quality bar

- Each screen answers one question at a glance (e.g. "Who is waiting?", "How full are we?", "Are we ready for NABH?").
- Large, clear numbers; consistent colours for statuses across modules (legend shown); plain-English labels; helpful empty states and confirmations; toasts for AJAX actions.
- Fast: pages load quickly on a mid-range phone; AJAX for status changes, bed actions, queue updates and charts.
- Indian formats everywhere: ₹ with lakh/crore grouping, dd-mm-yyyy, IST, Indian names and cities.
- Accessible: good contrast, visible focus, labelled form fields.

## 19. Security and privacy (even in a demo)

- Login required for all internal modules; role-based permissions checked in one `permissions.py` for every view and AJAX endpoint.
- Only fictional data; a visible "demo data" badge; no real patient data should ever be loaded into the demo (state this in the README).
- CSRF on all forms, upload validation (type and size from config), sanitized rich text and AI output, secrets only in `.env`, audit log.
- Add a short `docs/PRIVACY_NOTES.md` on how a live deployment would handle patient data (consent, access control, encryption at rest and in transit, data retention, India's DPDP Act), marked as general guidance to be reviewed by the hospital's legal advisor.

## 20. Tests

Slot booking (no double booking, leaves block slots), token sequence, OPD status flow, bed actions and occupancy calculation, MIS KPI calculations for a date range, Excel import mapping and validation, NABH readiness % per chapter, document review alerts, CAPA overdue logic, AI emergency-keyword safety reply (mock mode), AI booking creates a real appointment, role permissions (Front desk can't open MIS or NABH; Patient sees only the website), and output escaping.

## 21. Docs

- `README.md`: setup with venv, `.env`, migrations, `seed_demo`, `reset_demo`, logins, role switcher, how to rebrand with `brand_demo`, how to enable real AI.
- `docs/DEMO_SCRIPT.md`: a 15-minute walkthrough plus the four short versions, with talking points for each screen in operator language (accreditation, occupancy, collections, no-shows, front-desk load).
- `docs/MODULES.md`: each module, what is working in the demo, what is locked, and what a live version needs (e.g. HIS export format).
- `docs/CONFIGURATION.md` (section 2).

## 22. How to work

1. First show me the plan: folder structure, apps, models, URL map, the tour JSON format and the phases. Wait for my "go".
2. Build in phases. After each phase run `python manage.py check`, migrations and tests inside the venv, and fix all errors before moving on. **Priority order** (so a useful demo exists early):
   - **Phase 1:** setup, config, HospitalSettings, design system, header with role switcher and Modules menu, Demo Hub, seed basics
   - **Phase 2:** Management MIS (dashboard, charts, exceptions, Excel import, PDF summary)
   - **Phase 3:** NABH tracker (readiness, checklists, documents, audits, CAPA, incidents, indicators, report)
   - **Phase 4:** Hospital website and online booking with WhatsApp preview
   - **Phase 5:** Appointments & OPD (queue, tokens, token display, doctor queue) and Beds & IPD
   - **Phase 6:** Patient CRM and Automations
   - **Phase 7:** AI WhatsApp assistant (mock + Anthropic) and knowledge base
   - **Phase 8:** Guided tour (main + short tours), Explain mode, locked features, `brand_demo`, `reset_demo`
   - **Phase 9:** tests, docs, mobile and screen-share polish
3. At the end, give me the exact commands to run the demo, the URLs and the logins.
