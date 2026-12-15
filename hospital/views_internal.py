from datetime import datetime, timedelta

from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.permissions import module_required, user_role
from crm import messaging

from .forms import RegisterForm
from .models import Admission, Appointment, Bed, Department, Doctor, Patient, Ward
from .services import BookingError, book, find_or_create_patient, free_slots, issue_token, occupancy, set_status


def _err(msg, status=400):
    return JsonResponse({"ok": False, "error": msg}, status=status)


# ---------------- OPD -----------------
@module_required("opd")
def opd_board(request):
    today = timezone.localdate()
    appts = (Appointment.objects.filter(date=today).select_related("patient", "doctor", "department")
             .order_by("doctor__name", "time"))
    by_doctor = {}
    for a in appts:
        by_doctor.setdefault(a.doctor, []).append(a)
    counts = {s: 0 for s, _ in Appointment.STATUS}
    for a in appts:
        counts[a.status] += 1
    return render(request, "opd/board.html", {
        "by_doctor": by_doctor, "counts": counts, "total": len(appts), "today": today,
        "form": RegisterForm(), "statuses": Appointment.STATUS,
        "walkins": sum(1 for a in appts if a.source == "walkin"),
        "waiting": sum(1 for a in appts if a.status == "arrived")})


@require_POST
@module_required("opd")
def opd_status(request, pk):
    a = get_object_or_404(Appointment, pk=pk)
    status = request.POST.get("status")
    try:
        set_status(a, status)
    except BookingError as e:
        return _err(str(e))
    extra = {}
    if status == "no_show":
        r = messaging.send("no_show", a.patient.name, a.patient.mobile, trigger="Marked no-show", force=True,
                           doctor=a.doctor.name)
        extra["wa"] = r and r["wa"]
    if status == "completed":
        messaging.send("feedback", a.patient.name, a.patient.mobile, trigger="Visit completed", doctor=a.doctor.name)
    return JsonResponse({"ok": True, "status": a.status, "label": a.get_status_display(), "token": a.token_no,
                         "next": Appointment.FLOW.get(a.status, []), **extra})


@require_POST
@module_required("opd")
def opd_register(request):
    """Quick registration + walk-in: duplicate check by mobile, demo UHID, token issued."""
    form = RegisterForm(request.POST)
    if not form.is_valid():
        return JsonResponse({"ok": False, "errors": form.errors}, status=400)
    c = form.cleaned_data
    patient, created = find_or_create_patient(c["name"], c["mobile"], c["age"], c["gender"])
    today = timezone.localdate()
    a = Appointment.objects.create(appt_id="TMP", patient=patient, doctor=c["doctor"], department=c["doctor"].department,
                                   date=today, time=None, source="walkin", status="arrived", arrived_at=timezone.now(),
                                   visit_type="new" if created else "followup", fee=c["doctor"].consultation_fee)
    a.appt_id = f"AP{a.id:06d}"
    a.save(update_fields=["appt_id"])
    issue_token(a)
    note = "New patient registered" if created else "Existing patient found by mobile (no duplicate created)"
    return JsonResponse({"ok": True, "message": f"{note}. UHID {patient.uhid}, token {a.token_no} for {a.doctor.name}."})


@require_POST
@module_required("opd")
def opd_token(request, pk):
    a = get_object_or_404(Appointment, pk=pk)
    return JsonResponse({"ok": True, "token": issue_token(a)})


@module_required("opd")
def opd_reschedule(request, pk):
    a = get_object_or_404(Appointment, pk=pk)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "cancel":
            a.status = "cancelled"
            a.save(update_fields=["status"])
            r = messaging.send("cancel", a.patient.name, a.patient.mobile, trigger="Cancelled by front desk", force=True,
                               doctor=a.doctor.name, date=a.date.strftime("%d-%m-%Y"))
            return JsonResponse({"ok": True, "message": "Appointment cancelled.", "preview": r["message"], "wa": r["wa"]})
        try:
            day = datetime.strptime(request.POST.get("date", ""), "%Y-%m-%d").date()
            slot = datetime.strptime(request.POST.get("slot", ""), "%H:%M").time()
        except ValueError:
            return _err("Pick a date and a time.")
        if slot not in free_slots(a.doctor, day):
            return _err("That slot is not free.")
        a.date, a.time, a.status, a.token_no = day, slot, "booked", None
        a.save()
        r = messaging.send("reschedule", a.patient.name, a.patient.mobile, trigger="Rescheduled", force=True,
                           doctor=a.doctor.name, date=day.strftime("%d-%m-%Y"), time=slot.strftime("%I:%M %p"))
        return JsonResponse({"ok": True, "message": "Appointment moved.", "preview": r["message"], "wa": r["wa"]})
    return JsonResponse({"ok": True, "appt": {"id": a.id, "doctor": a.doctor_id, "patient": a.patient.name}})


@module_required("opd")
def no_shows(request):
    since = timezone.localdate() - timedelta(days=7)
    qs = Appointment.objects.filter(status="no_show", date__gte=since).select_related("patient", "doctor").order_by("-date")
    return render(request, "opd/no_shows.html", {"appts": qs})


@require_POST
@module_required("opd")
def no_show_message(request, pk):
    a = get_object_or_404(Appointment, pk=pk)
    r = messaging.send("no_show", a.patient.name, a.patient.mobile, trigger="Rebooking message", force=True,
                       doctor=a.doctor.name)
    return JsonResponse({"ok": True, "preview": r["message"], "wa": r["wa"]})


def token_display(request):
    """Waiting-area TV screen. Public on purpose (no patient names shown, only tokens)."""
    return render(request, "opd/token_display.html")


def token_data(request):
    today = timezone.localdate()
    out = []
    for d in Doctor.objects.filter(appointments__date=today).distinct().select_related("department"):
        appts = Appointment.objects.filter(doctor=d, date=today, token_no__isnull=False)
        now = appts.filter(status="in_consultation").order_by("token_no").first()
        waiting = list(appts.filter(status="arrived").order_by("token_no").values_list("token_no", flat=True)[:4])
        out.append({"doctor": d.name, "dept": d.department.name, "room": d.room,
                    "now": now.token_no if now else None, "next": waiting})
    return JsonResponse({"doctors": out, "time": timezone.localtime().strftime("%I:%M %p")})


@module_required("opd")
def doctor_queue(request):
    doctor = getattr(request.user, "doctor", None)
    if not doctor and request.GET.get("doctor"):
        doctor = Doctor.objects.filter(id=request.GET["doctor"]).first()
    if not doctor:
        doctor = Doctor.objects.filter(appointments__date=timezone.localdate()).first() or Doctor.objects.first()
    today = timezone.localdate()
    appts = Appointment.objects.filter(doctor=doctor, date=today).exclude(status="cancelled").select_related("patient")
    current = appts.filter(status="in_consultation").first()
    waiting = appts.filter(status="arrived").order_by("token_no")
    return render(request, "opd/doctor_queue.html", {
        "doctor": doctor, "appts": appts, "current": current, "waiting": waiting,
        "done": appts.filter(status="completed").count(), "doctors": Doctor.objects.all(),
        "is_doctor_user": user_role(request.user) == "doctor"})


@require_POST
@module_required("opd")
def doctor_call_next(request, doctor_id):
    today = timezone.localdate()
    cur = Appointment.objects.filter(doctor_id=doctor_id, date=today, status="in_consultation").first()
    if cur:
        return _err(f"Finish token {cur.token_no} first.")
    nxt = Appointment.objects.filter(doctor_id=doctor_id, date=today, status="arrived").order_by("token_no").first()
    if not nxt:
        return _err("Nobody is waiting.")
    set_status(nxt, "in_consultation")
    return JsonResponse({"ok": True, "message": f"Calling token {nxt.token_no}: {nxt.patient.name}"})


@require_POST
@module_required("opd")
def doctor_complete(request, pk):
    a = get_object_or_404(Appointment, pk=pk)
    a.note = request.POST.get("note", "")[:1000]
    fu = request.POST.get("follow_up_date")
    if fu:
        try:
            a.follow_up_date = datetime.strptime(fu, "%Y-%m-%d").date()
        except ValueError:
            return _err("Invalid follow-up date.")
    a.save(update_fields=["note", "follow_up_date"])
    try:
        set_status(a, "completed")
    except BookingError as e:
        return _err(str(e))
    msg = "Consultation completed."
    if a.follow_up_date:
        messaging.send("follow_up", a.patient.name, a.patient.mobile, trigger="Follow-up date set",
                       doctor=a.doctor.name, date=a.follow_up_date.strftime("%d-%m-%Y"))
        msg += f" Follow-up reminder scheduled for {a.follow_up_date:%d-%m-%Y}."
    return JsonResponse({"ok": True, "message": msg})


# ---------------- Beds -----------------
@module_required("beds")
def bed_board(request):
    wards = Ward.objects.prefetch_related("beds").all()
    current = dict(Admission.objects.filter(discharged_on__isnull=True, bed__isnull=False)
                   .values_list("bed_id", "patient__name"))
    data = []
    for w in wards:
        beds = list(w.beds.all())
        for b in beds:
            b.patient_name = current.get(b.id, "")
        occ = sum(1 for b in beds if b.status == "occupied")
        usable = sum(1 for b in beds if b.status != "blocked")
        data.append({"ward": w, "beds": beds, "occ": occ, "usable": usable,
                     "pct": round(occ * 100 / usable) if usable else 0})
    counts = {s: Bed.objects.filter(status=s).count() for s, _ in Bed.STATUS}
    return render(request, "beds/board.html", {"wards": data, "counts": counts, "occ": occupancy(),
                                               "doctors": Doctor.objects.all(), "statuses": Bed.STATUS,
                                               "payers": Admission.PAYER})


@module_required("beds")
def bed_detail(request, pk):
    b = get_object_or_404(Bed, pk=pk)
    adm = b.current_admission
    return JsonResponse({"id": b.id, "label": str(b), "status": b.status, "status_label": b.get_status_display(),
                         "admission": adm and {"patient": adm.patient.name, "uhid": adm.patient.uhid,
                                               "doctor": adm.doctor and adm.doctor.name,
                                               "since": timezone.localtime(adm.admitted_on).strftime("%d-%m-%Y"),
                                               "los": adm.los_days, "payer": adm.get_payer_type_display(),
                                               "expected": adm.expected_discharge and adm.expected_discharge.strftime("%d-%m-%Y")},
                         "vacant_beds": [{"id": x.id, "label": str(x)} for x in Bed.objects.filter(status="vacant").select_related("ward")[:200]]})


@require_POST
@module_required("beds")
def bed_action(request, pk):
    b = get_object_or_404(Bed, pk=pk)
    action = request.POST.get("action")
    adm = b.current_admission
    if action == "admit":
        if b.status not in ("vacant", "reserved"):
            return _err("Bed is not free.")
        name, mobile = request.POST.get("name", "").strip(), request.POST.get("mobile", "").strip()
        if not name or len("".join(c for c in mobile if c.isdigit())) < 10:
            return _err("Enter patient name and 10-digit mobile.")
        patient, _ = find_or_create_patient(name, mobile, request.POST.get("age") or None, request.POST.get("gender", "M"))
        doctor = Doctor.objects.filter(id=request.POST.get("doctor")).first()
        days = int(request.POST.get("expected_days") or 3)
        Admission.objects.create(patient=patient, bed=b, ward=b.ward, doctor=doctor,
                                 department=doctor.department if doctor else None, admitted_on=timezone.now(),
                                 expected_discharge=timezone.localdate() + timedelta(days=days),
                                 payer_type=request.POST.get("payer", "cash"), reason=request.POST.get("reason", "")[:120])
        b.status = "occupied"
        msg = f"{patient.name} admitted to {b}."
    elif action == "discharge":
        if not adm:
            return _err("No patient in this bed.")
        adm.discharged_on = timezone.now()
        adm.save(update_fields=["discharged_on"])
        b.status = "cleaning"
        messaging.send("post_discharge", adm.patient.name, adm.patient.mobile, trigger="Discharge (sent after 2 days)",
                       doctor=adm.doctor.name if adm.doctor else "your doctor")
        msg = f"{adm.patient.name} discharged. Bed marked for cleaning."
    elif action == "transfer":
        target = Bed.objects.filter(id=request.POST.get("to_bed"), status="vacant").first()
        if not adm or not target:
            return _err("Choose a vacant bed to transfer to.")
        adm.bed, adm.ward = target, target.ward
        adm.save(update_fields=["bed", "ward"])
        target.status = "occupied"
        target.save(update_fields=["status"])
        b.status = "cleaning"
        msg = f"{adm.patient.name} moved to {target}."
    elif action in ("cleaning", "vacant", "reserved", "blocked"):
        if adm:
            return _err("Discharge or transfer the patient first.")
        b.status = action
        msg = f"{b} marked {action}."
    else:
        return _err("Unknown action.")
    b.save(update_fields=["status"])
    return JsonResponse({"ok": True, "message": msg, "occ": occupancy()})


@module_required("beds")
def admissions(request):
    tab = request.GET.get("tab", "current")
    qs = Admission.objects.select_related("patient", "bed__ward", "doctor", "department")
    if tab == "discharged":
        qs = qs.filter(discharged_on__isnull=False).order_by("-discharged_on")[:100]
    else:
        qs = qs.filter(discharged_on__isnull=True).order_by("expected_discharge")
    return render(request, "beds/admissions.html", {"admissions": qs, "tab": tab, "today": timezone.localdate()})
