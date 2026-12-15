"""All MIS KPI calculations in one place (each documented in KPI_HELP for the 'i' tooltips)."""
from collections import defaultdict
from datetime import datetime, time, timedelta

from django.db.models import Count, Q, Sum
from django.utils import timezone

from config import demo_config as C
from crm.models import Lead
from hospital.models import Admission, Appointment, Bed, Department, Doctor, Ward

from .models import Collection, TPAClaim

VISIT = ["arrived", "in_consultation", "completed"]

KPI_HELP = {
    "opd": "Patients who arrived for OPD in the period (arrived, in consultation or completed). Split by new vs follow-up.",
    "admissions": "IPD admissions with admission date in the period.",
    "discharges": "IPD discharges with discharge date in the period.",
    "occupancy": "Average over the period of (occupied beds / beds in service) per day. Today uses the live bed board.",
    "alos": "Average length of stay = total inpatient days of patients discharged in the period / number of discharges.",
    "collections": "Sum of all receipts in the period, by payer (cash/UPI/card, insurance/TPA, government scheme).",
    "tpa": "Claims submitted to insurers/TPAs that are still pending or have a query. Ageing counted from submission date.",
    "no_show": "No-shows / appointments that were due in the period (excluding cancelled and walk-ins).",
    "online": "Share of OPD bookings made online (website + AI assistant) vs walk-in / phone.",
    "enquiries": "New enquiries in the CRM in the period. Conversion = enquiries that reached visited or admitted / package.",
}


def period(key, start=None, end=None):
    today = timezone.localdate()
    if key == "yesterday":
        d = today - timedelta(days=1)
        return d, d
    if key == "week":
        return today - timedelta(days=today.weekday()), today
    if key == "month":
        return today.replace(day=1), today
    if key == "custom" and start and end:
        try:
            s = datetime.strptime(start, "%Y-%m-%d").date()
            e = datetime.strptime(end, "%Y-%m-%d").date()
            return (s, e) if s <= e else (e, s)
        except ValueError:
            pass
    return today, today


def _days(start, end):
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def occupancy_series(start, end, ward=None):
    """Average occupancy % for each day (from admissions overlapping the day). Today = live bed board."""
    today = timezone.localdate()
    beds = Bed.objects.exclude(status="blocked")
    if ward:
        beds = beds.filter(ward=ward)
    total = beds.count() or 1
    adm = Admission.objects.filter(admitted_on__date__lte=end).filter(Q(discharged_on__isnull=True) | Q(discharged_on__date__gte=start))
    if ward:
        adm = adm.filter(ward=ward)
    spans = [(timezone.localtime(a).date(), timezone.localtime(d).date() if d else None)
             for a, d in adm.values_list("admitted_on", "discharged_on")]
    out = []
    for day in _days(start, end):
        if day == today:
            occ = beds.filter(status="occupied").count()
        else:
            occ = sum(1 for s, e in spans if s <= day and (e is None or e > day))
        out.append(round(min(occ, total) * 100 / total, 1))
    return out


def kpis(start, end, dept=None):
    today = timezone.localdate()
    ap = Appointment.objects.filter(date__range=(start, end))
    adm = Admission.objects.all()
    col = Collection.objects.filter(date__range=(start, end))
    leads = Lead.objects.filter(created__date__range=(start, end))
    if dept:
        ap, adm, col, leads = ap.filter(department=dept), adm.filter(department=dept), col.filter(department=dept), leads.filter(department=dept)
    visits = ap.filter(status__in=VISIT)
    opd_total = visits.count()
    opd_new = visits.filter(visit_type="new").count()
    admissions = adm.filter(admitted_on__date__range=(start, end)).count()
    disc = adm.filter(discharged_on__date__range=(start, end))
    discharges = disc.count()
    los_days = sum(max(1, (d - a).days) for a, d in disc.values_list("admitted_on", "discharged_on"))
    alos = round(los_days / discharges, 1) if discharges else 0
    occ = occupancy_series(start, end)
    occupancy_pct = round(sum(occ) / len(occ), 1) if occ else 0
    by_payer = {k: 0 for k, _ in Collection.PAYERS}
    for r in col.values("payer").annotate(s=Sum("amount")):
        by_payer[r["payer"]] = r["s"] or 0
    due = ap.filter(date__lte=today).exclude(status="cancelled").exclude(source="walkin")
    due = due.exclude(date=today, status="booked")  # today's not-yet-arrived are not no-shows yet
    due_n = due.count()
    ns = due.filter(status="no_show").count()
    booked = ap.exclude(status="cancelled")
    online = booked.filter(source__in=["online", "ai"]).count()
    walkin = booked.filter(source__in=["walkin", "phone"]).count()
    n_leads = leads.count()
    conv = leads.filter(stage__in=["visited", "converted"]).count()
    claims = TPAClaim.objects.filter(status__in=["pending", "query"])
    aged = claims.filter(submitted_on__lt=today - timedelta(days=C.TPA_CLAIM_AGEING_DAYS))
    return {
        "opd_total": opd_total, "opd_new": opd_new, "opd_followup": opd_total - opd_new,
        "admissions": admissions, "discharges": discharges, "alos": alos,
        "occupancy_pct": occupancy_pct, "occupancy_now": occupancy_series(today, today)[0],
        "collections": by_payer, "collections_total": sum(by_payer.values()),
        "tpa_outstanding": claims.aggregate(s=Sum("amount"))["s"] or 0, "tpa_count": claims.count(),
        "tpa_aged": aged.count(), "tpa_aged_amount": aged.aggregate(s=Sum("amount"))["s"] or 0,
        "no_show_pct": round(ns * 100 / due_n, 1) if due_n else 0, "no_shows": ns,
        "online": online, "walkin": walkin, "online_pct": round(online * 100 / (online + walkin), 1) if online + walkin else 0,
        "enquiries": n_leads, "conversion_pct": round(conv * 100 / n_leads, 1) if n_leads else 0,
    }


def charts(start, end, dept=None):
    # widen single-day ranges for trend charts so they stay meaningful
    t_start = min(start, end - timedelta(days=13))
    days = _days(t_start, end)
    ap = Appointment.objects.filter(date__range=(t_start, end), status__in=VISIT)
    col = Collection.objects.filter(date__range=(start, end))
    ap_range = Appointment.objects.filter(date__range=(start, end), status__in=VISIT)
    if dept:
        ap, col, ap_range = ap.filter(department=dept), col.filter(department=dept), ap_range.filter(department=dept)
    trend_new, trend_fu = defaultdict(int), defaultdict(int)
    for d, vt, n in ap.values_list("date", "visit_type").annotate(n=Count("id")).values_list("date", "visit_type", "n"):
        (trend_new if vt == "new" else trend_fu)[d] += n
    dept_opd = dict(ap_range.values_list("department__name").annotate(n=Count("id")).values_list("department__name", "n"))
    dept_rev = dict(col.values_list("department__name").annotate(s=Sum("amount")).values_list("department__name", "s"))
    dnames = [d.name for d in Department.objects.all()]
    doc = list(ap_range.values("doctor__name").annotate(n=Count("id")).order_by("-n")[:10])
    wards = Ward.objects.all()
    o_start = max(t_start, end - timedelta(days=29))
    occ_days = _days(o_start, end)
    ward_series = [{"label": w.name, "data": occupancy_series(o_start, end, w)} for w in wards]
    payer = {lbl: col.filter(payer=k).aggregate(s=Sum("amount"))["s"] or 0 for k, lbl in Collection.PAYERS}
    leads = Lead.objects.filter(created__date__range=(t_start, end))
    src = dict(Lead.SOURCES)
    referral = [{"label": src.get(r["source"], r["source"]), "n": r["n"]} for r in
                leads.values("source").annotate(n=Count("id")).order_by("-n")[:6]]
    return {
        "trend": {"labels": [d.strftime("%d-%m") for d in days], "new": [trend_new[d] for d in days],
                  "followup": [trend_fu[d] for d in days]},
        "dept": {"labels": dnames, "opd": [dept_opd.get(n, 0) for n in dnames], "revenue": [dept_rev.get(n, 0) for n in dnames]},
        "doctor": {"labels": [d["doctor__name"] for d in doc], "data": [d["n"] for d in doc]},
        "occupancy": {"labels": [d.strftime("%d-%m") for d in occ_days], "series": ward_series},
        "payer": {"labels": list(payer.keys()), "data": list(payer.values())},
        "referral": {"labels": [r["label"] for r in referral], "data": [r["n"] for r in referral]},
    }


def exceptions(start, end):
    from nabh.models import CAPA, ControlledDocument, Requirement
    today = timezone.localdate()
    out = []
    for w in Ward.objects.all():
        beds = w.beds.exclude(status="blocked")
        n = beds.count()
        occ = beds.filter(status="occupied").count()
        if n and occ * 100 / n >= C.WARD_ALERT_OCCUPANCY:
            out.append({"level": "danger", "icon": "hospital", "text": f"{w.name} is {round(occ * 100 / n)}% full ({occ}/{n} beds)."})
    s = end - timedelta(days=29) if start == end else start  # single day: look at the last 30 days
    for d in Doctor.objects.all():
        due = Appointment.objects.filter(doctor=d, date__range=(s, min(end, today))).exclude(status="cancelled").exclude(source="walkin").exclude(date=today, status="booked")
        n = due.count()
        if n >= 10:
            pct = due.filter(status="no_show").count() * 100 / n
            if pct >= C.DOCTOR_NO_SHOW_ALERT_PCT:
                out.append({"level": "warning", "icon": "person-x", "text": f"{d.name}: {pct:.0f}% no-shows - turn on evening-before reminders."})
    aged = TPAClaim.objects.filter(status__in=["pending", "query"], submitted_on__lt=today - timedelta(days=C.TPA_CLAIM_AGEING_DAYS))
    if aged.exists():
        amt = aged.aggregate(s=Sum("amount"))["s"]
        from core.templatetags.demo_tags import inr_short
        out.append({"level": "danger", "icon": "hourglass-split",
                    "text": f"{aged.count()} TPA claims older than {C.TPA_CLAIM_AGEING_DAYS} days ({inr_short(amt)} stuck)."})
    r = Requirement.objects.exclude(status="compliant").filter(due_date__lt=today).count()
    docs = ControlledDocument.objects.filter(is_current=True, next_review_date__lt=today).count()
    capa = CAPA.objects.exclude(status="closed").filter(due_date__lt=today).count()
    if r or docs or capa:
        out.append({"level": "warning", "icon": "patch-exclamation",
                    "text": f"NABH: {r} checklist items, {docs} documents and {capa} CAPAs overdue."})
    return out
