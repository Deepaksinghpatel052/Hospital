"""
Single place for every app-level constant of the demo.
Values that change per deployment / secret live in .env (see docs/CONFIGURATION.md).
Branding that changes per hospital lives in the HospitalSettings model (seeded from HOSPITAL_DEFAULTS).
"""

HOSPITAL_DEFAULTS = {
    "name": "Nirvaha Multispeciality Hospital",
    "tagline": "Care that stays with you",
    "city": "Hyderabad",
    "address": "Plot 12, Sample Road, Madhapur, Hyderabad 500081 (fictional)",
    "phone": "040-4000-0000",
    "emergency_number": "040-4000-0108",
    "whatsapp": "919800000001",
    "email": "care@nirvaha.example",
    "bed_count": 120,
    "primary_color": "#0e7490",
    "accent_color": "#f59e0b",
    "nabh_status": "Preparing for NABH full accreditation",
    "opd_timings": "Mon-Sat 9:00 am - 8:00 pm, Sun 10:00 am - 1:00 pm",
    "visiting_hours": "11:00 am - 1:00 pm and 5:00 pm - 7:00 pm",
}

DEPARTMENTS = [
    ("General Medicine", "heart-pulse"), ("Cardiology", "heart"), ("Orthopaedics", "person-wheelchair"),
    ("Obstetrics & Gynaecology", "gender-female"), ("Paediatrics", "balloon"), ("General Surgery", "scissors"),
    ("ENT", "ear"), ("Dermatology", "droplet-half"), ("Nephrology", "water"),
    ("Emergency & Critical Care", "truck-front"),
]

WARDS = [  # name, type, floor, beds, daily rate
    ("General Ward A", "General", 1, 30, 1500), ("General Ward B", "General", 1, 24, 1500),
    ("Semi-private", "Semi-private", 2, 24, 3000), ("Private", "Private", 3, 18, 5500),
    ("ICU", "ICU", 2, 14, 12000), ("NICU", "NICU", 4, 10, 9000),
]

INSURANCE_PARTNERS = ["Sample Health Insurance", "Demo General TPA", "Example Assure", "Placeholder Care TPA",
                      "Model Mediclaim", "Arogyasri (State scheme)", "PM-JAY (Central scheme)", "CGHS / ECHS"]

# Module flags (default); runtime switches are editable in Admin -> Module switches
MODULES = [
    # key, label, icon, url name, roles that can open it, one line, problem solved
    ("website", "Hospital Website", "globe2", "website:home", ["patient", "*"],
     "Patient-facing site with online booking.", "Patients cannot book or find doctors easily online."),
    ("opd", "Appointments & OPD", "calendar-check", "hospital:opd_board", ["frontdesk", "doctor", "management", "admin"],
     "OPD board, tokens, waiting-area display, doctor queue.", "Crowded front desk and long, unclear waiting."),
    ("beds", "Beds & IPD", "hospital", "hospital:bed_board", ["frontdesk", "management", "admin"],
     "Live bed board with admit, transfer and discharge.", "Nobody knows how many beds are free right now."),
    ("crm", "Patient CRM", "people", "crm:pipeline", ["marketing", "frontdesk", "management", "admin"],
     "Every enquiry tracked until it becomes a visit.", "Enquiries from calls, camps and web are lost."),
    ("mis", "Management MIS", "graph-up-arrow", "mis:dashboard", ["management", "admin"],
     "Owner's one-screen view: OPD, occupancy, collections.", "Owner waits for month-end reports."),
    ("nabh", "NABH Tracker", "patch-check", "nabh:dashboard", ["quality", "management", "admin"],
     "Readiness by chapter, documents, audits, CAPA.", "NABH preparation lives in scattered files."),
    ("assistant", "AI WhatsApp Assistant", "whatsapp", "assistant:simulator", ["patient", "*"],
     "Answers patient questions and books appointments 24x7.", "Front desk phones ring all day with the same questions."),
    ("automations", "Automations", "lightning-charge", "crm:automations", ["marketing", "frontdesk", "management", "admin"],
     "Reminders, follow-ups and summaries sent automatically.", "No-shows and missed follow-ups."),
    ("admin", "Admin Panel", "gear", "admin:index", ["admin"],
     "Users, branding, doctors, schedules, content, audit log.", "Changes need a developer."),
]

ROLES = [  # key, label, username, home url name, icon
    ("patient", "Patient (website)", None, "website:home", "person"),
    ("frontdesk", "Front desk", "frontdesk", "hospital:opd_board", "pc-display"),
    ("doctor", "Doctor", "doctor", "hospital:doctor_queue", "clipboard2-pulse"),
    ("management", "Management", "management", "mis:dashboard", "graph-up"),
    ("quality", "Quality / NABH", "quality", "nabh:dashboard", "patch-check"),
    ("marketing", "Marketing", "marketing", "crm:pipeline", "megaphone"),
    ("admin", "Admin", "admin", "core:hub", "gear"),
]
DEMO_PASSWORD = "demo12345"

LOCKED_FEATURES = [
    ("his", "Live HIS / LIS / PACS integration", "plug", "Pull OPD, IPD, lab and imaging data from your HIS automatically, so nobody re-enters anything."),
    ("abdm", "ABDM / ABHA integration", "fingerprint", "Link patient ABHA IDs and share records under the national digital health mission."),
    ("payments", "Online payments", "credit-card", "Collect appointment and package fees online, reducing desk queues and no-shows."),
    ("tele", "Teleconsultation (video)", "camera-video", "Let doctors see follow-up patients on video, keeping the patient with your hospital."),
    ("pharmacy", "Pharmacy and inventory", "capsule", "Track stock, expiry and consumption so nothing runs out or expires on the shelf."),
    ("tpa", "Insurance / TPA claim workflow", "file-earmark-medical", "Track every pre-auth and claim stage so collections from insurers come in faster."),
    ("waba", "WhatsApp Business API auto-send", "whatsapp", "Send reminders automatically and run the assistant on your real WhatsApp number."),
    ("app", "Patient mobile app", "phone", "Branded app for bookings, reports and reminders."),
    ("multibranch", "Multi-branch dashboard", "diagram-3", "One dashboard across all hospitals and clinics in your group."),
]

TOUR_STEPS_FILE = "tour/tour_steps.json"
PAGINATION = 25
SLOT_MINUTES_DEFAULT = 15
KPI_TARGETS = {"occupancy_pct": 80, "no_show_pct": 8, "alos_days": 4.0, "conversion_pct": 35}
WARD_ALERT_OCCUPANCY = 90
TPA_CLAIM_AGEING_DAYS = 45
DOCTOR_NO_SHOW_ALERT_PCT = 12
DOC_REVIEW_ALERT_DAYS = 30
REMINDER_TIMINGS = {"evening_before": "18:00", "post_discharge_days": 2, "feedback_after_hours": 4}
UPLOAD_MAX_MB = 5
UPLOAD_ALLOWED_EXT = [".pdf", ".png", ".jpg", ".jpeg", ".docx", ".xlsx", ".csv", ".txt"]
IMPORT_ALLOWED_EXT = [".csv", ".xlsx"]
AI_TOP_K = 4
EMERGENCY_KEYWORDS = ["chest pain", "breathless", "can't breathe", "cannot breathe", "difficulty breathing",
                      "heavy bleeding", "bleeding a lot", "unconscious", "fainted", "not breathing", "stroke",
                      "seizure", "fits", "heart attack", "accident", "poison", "suicide", "severe burn", "choking"]
MEDICAL_ADVICE_KEYWORDS = ["dose", "dosage", "which medicine", "what medicine", "tablet", "should i take",
                           "diagnose", "diagnosis", "is it serious", "what disease", "treatment for", "cure for",
                           "antibiotic", "prescribe", "mg"]
QUALITY_INDICATORS = [  # name, unit, target, higher is better
    ("Hand-hygiene compliance", "%", 90, True), ("Patient falls per 1000 patient days", "rate", 0.5, False),
    ("Medication errors per 1000 prescriptions", "rate", 1.0, False), ("Re-admissions within 30 days", "%", 3, False),
    ("Patient feedback score", "/5", 4.5, True), ("Surgical site infection rate", "%", 1.5, False),
]
NABH_CHAPTERS = [
    ("AAC", "Access, Assessment and Continuity of Care"), ("COP", "Care of Patients"),
    ("MOM", "Management of Medication"), ("PRE", "Patient Rights and Education"),
    ("HIC", "Hospital Infection Control"), ("PSQ", "Patient Safety and Quality Improvement"),
    ("ROM", "Responsibilities of Management"), ("FMS", "Facility Management and Safety"),
    ("HRM", "Human Resource Management"), ("IMS", "Information Management System"),
]
STATUS_COLORS = {  # one palette for statuses across modules
    "success": "#16a34a", "warning": "#d97706", "danger": "#dc2626", "info": "#0284c7", "muted": "#64748b",
}
