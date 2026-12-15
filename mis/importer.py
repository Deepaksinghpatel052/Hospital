"""HIS / Excel import: read CSV or XLSX, map columns once (saved per report type), validate, import."""
import csv
import io
from datetime import datetime

from django.db import transaction
from django.utils import timezone

from hospital.models import Admission, Appointment, Department, Doctor, Patient, Ward

from .models import Collection

FIELDS = {
    "opd": [("date", "Visit date", True), ("patient_name", "Patient name", True), ("mobile", "Mobile", False),
            ("doctor", "Doctor", False), ("department", "Department", True), ("visit_type", "New / Follow-up", False),
            ("fee", "Fee", False)],
    "ipd": [("admission_date", "Admission date", True), ("discharge_date", "Discharge date", False),
            ("patient_name", "Patient name", True), ("department", "Department", True), ("ward", "Ward", False),
            ("payer", "Payer", False)],
    "collections": [("date", "Date", True), ("department", "Department", False), ("payer", "Payer", True),
                    ("amount", "Amount", True), ("service", "OPD / IPD / Package", False)],
}


def read_rows(path):
    if str(path).lower().endswith(".xlsx"):
        from openpyxl import load_workbook
        wb = load_workbook(path, read_only=True, data_only=True)
        ws = wb.active
        it = ws.iter_rows(values_only=True)
        headers = [str(h).strip() if h is not None else "" for h in next(it)]
        rows = [dict(zip(headers, r)) for r in it if any(c not in (None, "") for c in r)]
        return headers, rows
    with open(path, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = [r for r in reader if any((v or "").strip() for v in r.values())]
        return [h.strip() for h in reader.fieldnames], rows


SYNONYMS = {  # common HIS export column names
    "date": ["visit date", "bill date", "date"], "patient_name": ["patient name", "patient"],
    "mobile": ["mobile", "phone", "contact"], "doctor": ["consultant", "doctor"],
    "department": ["speciality", "specialty", "department", "dept"], "visit_type": ["visit type", "new / follow"],
    "fee": ["consultation fee", "fee"], "admission_date": ["admission date", "doa"], "discharge_date": ["discharge date", "dod"],
    "ward": ["ward", "bed category"], "payer": ["payer", "payment mode", "mode"], "amount": ["net amount", "amount"],
    "service": ["service type", "service"],
}


def guess_mapping(report, headers):
    m = {}
    norm = {h.lower().replace("_", " ").strip(): h for h in headers}
    for key, label, _ in FIELDS[report]:
        for cand in SYNONYMS.get(key, []) + [key.replace("_", " "), label.lower()]:
            for n, h in norm.items():
                if cand in n or n in cand:
                    m[key] = h
                    break
            if key in m:
                break
    return m


def parse_date(v):
    if isinstance(v, datetime):
        return v.date()
    if hasattr(v, "year") and hasattr(v, "month"):
        return v
    s = str(v or "").strip()
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%d-%m-%y", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def _dept(name):
    name = str(name or "").strip().lower()
    for d in Department.objects.all():
        if name and (name in d.name.lower() or d.name.lower().startswith(name[:5])):
            return d
    return None


def _payer(v):
    v = str(v or "").lower()
    if any(x in v for x in ("tpa", "insur", "mediclaim")):
        return "insurance"
    if any(x in v for x in ("scheme", "pmjay", "pm-jay", "arogya", "cghs", "echs", "govt")):
        return "scheme"
    return "cash"


def validate(report, rows, mapping):
    """Returns list of (row_no, cleaned dict or None, errors list)."""
    out = []
    for i, row in enumerate(rows, start=2):
        get = lambda k: row.get(mapping.get(k, ""), "")  # noqa: E731
        errors, c = [], {}
        for key, label, required in FIELDS[report]:
            val = get(key)
            if required and (val is None or str(val).strip() == ""):
                errors.append(f"{label} is empty")
        if report == "opd":
            c["date"] = parse_date(get("date"))
            c["dept"] = _dept(get("department"))
            c["name"] = str(get("patient_name") or "").strip()
            c["mobile"] = "".join(ch for ch in str(get("mobile") or "") if ch.isdigit())[-10:] or "9800000000"
            c["doctor"] = Doctor.objects.filter(name__icontains=str(get("doctor") or "").replace("Dr.", "").strip()).first() if get("doctor") else None
            c["visit_type"] = "followup" if "f" in str(get("visit_type") or "").lower()[:2] else "new"
            try:
                c["fee"] = int(float(get("fee") or 0))
            except ValueError:
                errors.append("Fee is not a number")
        elif report == "ipd":
            c["admitted"] = parse_date(get("admission_date"))
            c["discharged"] = parse_date(get("discharge_date")) if get("discharge_date") else None
            c["dept"] = _dept(get("department"))
            c["name"] = str(get("patient_name") or "").strip()
            w = str(get("ward") or "").lower()
            c["ward"] = next((x for x in Ward.objects.all() if w and (w in x.name.lower() or w in x.ward_type.lower())), None)
            c["payer"] = _payer(get("payer"))
            if c["discharged"] and c["admitted"] and c["discharged"] < c["admitted"]:
                errors.append("Discharge before admission")
        else:
            c["date"] = parse_date(get("date"))
            c["dept"] = _dept(get("department"))
            c["payer"] = _payer(get("payer"))
            s = str(get("service") or "opd").lower()
            c["service"] = "ipd" if "ipd" in s else "package" if "pack" in s else "opd"
            try:
                c["amount"] = int(float(str(get("amount") or "0").replace(",", "").replace("₹", "")))
                if c["amount"] <= 0:
                    errors.append("Amount must be more than 0")
            except ValueError:
                errors.append("Amount is not a number")
        for dk in ("date", "admitted"):
            if dk in c and c[dk] is None and not any("date" in e.lower() for e in errors):
                errors.append("Date not understood (use dd-mm-yyyy)")
        if "dept" in c and c["dept"] is None and report != "collections":
            errors.append("Department not found")
        out.append((i, None if errors else c, errors))
    return out


@transaction.atomic
def do_import(report, validated):
    n = 0
    for _, c, errors in validated:
        if errors:
            continue
        if report == "opd":
            p = Patient.objects.create(uhid="TMP", name=c["name"], mobile=c["mobile"])
            p.uhid = f"NVH{100000 + p.id}"
            p.save(update_fields=["uhid"])
            doctor = c["doctor"] or c["dept"].doctors.first()
            a = Appointment.objects.create(appt_id="TMP", patient=p, doctor=doctor, department=c["dept"], date=c["date"],
                                           status="completed", source="import", visit_type=c["visit_type"], fee=c["fee"])
            a.appt_id = f"AP{a.id:06d}"
            a.save(update_fields=["appt_id"])
        elif report == "ipd":
            p = Patient.objects.create(uhid="TMP", name=c["name"], mobile="9800000000")
            p.uhid = f"NVH{100000 + p.id}"
            p.save(update_fields=["uhid"])
            tz = timezone.get_current_timezone()
            Admission.objects.create(patient=p, bed=None, ward=c["ward"], department=c["dept"], payer_type=c["payer"],
                                     admitted_on=datetime.combine(c["admitted"], datetime.min.time().replace(hour=10), tz),
                                     discharged_on=datetime.combine(c["discharged"], datetime.min.time().replace(hour=12), tz) if c["discharged"] else None)
        else:
            Collection.objects.create(date=c["date"], department=c["dept"], payer=c["payer"], service=c["service"],
                                      amount=c["amount"], source="import")
        n += 1
    return n
