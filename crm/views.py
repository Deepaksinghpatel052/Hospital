from datetime import datetime, timedelta

from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.models import HospitalSettings
from core.permissions import module_required
from core.utils import wa_link
from hospital.models import Admission, Appointment
from hospital.models import Department, Doctor, HealthPackage, Patient

from . import messaging
from .models import AutomationLog, CallLog, Lead, MessageTemplate


@module_required("crm")
def pipeline(request):
    qs = Lead.objects.select_related("department", "doctor", "package")
    src = request.GET.get("source", "")
    if src:
        qs = qs.filter(source=src)
    cols = []
    for key, label in Lead.STAGES:
        items = list(qs.filter(stage=key)[:40])
        cols.append({"key": key, "label": label, "leads": items, "count": qs.filter(stage=key).count()})
    today = timezone.localdate()
    open_qs = Lead.objects.exclude(stage__in=["converted", "lost"])
    return render(request, "crm/pipeline.html", {
        "cols": cols, "sources": Lead.SOURCES, "src": src,
        "due_today": open_qs.filter(follow_up_date=today).count(),
        "overdue": open_qs.filter(follow_up_date__lt=today).count(),
        "departments": Department.objects.all(), "packages": HealthPackage.objects.all()})


@require_POST
@module_required("crm")
def move(request, pk):
    lead = get_object_or_404(Lead, pk=pk)
    stage = request.POST.get("stage")
    if stage not in dict(Lead.STAGES):
        return JsonResponse({"ok": False, "error": "Unknown stage"}, status=400)
    lead.stage = stage
    lead.save(update_fields=["stage", "updated"])
    return JsonResponse({"ok": True, "message": f"{lead.name} moved to {lead.get_stage_display()}."})


@require_POST
@module_required("crm")
def create(request):
    name, mobile = request.POST.get("name", "").strip(), request.POST.get("mobile", "").strip()
    if not name or len(mobile) < 10:
        return JsonResponse({"ok": False, "error": "Name and 10-digit mobile are required."}, status=400)
    lead = Lead.objects.create(
        name=name[:100], mobile=mobile[:15], source=request.POST.get("source", "phone"),
        department=Department.objects.filter(id=request.POST.get("department") or 0).first(),
        package=HealthPackage.objects.filter(id=request.POST.get("package") or 0).first(),
        enquiry_type=request.POST.get("enquiry_type", "consultation"), details=request.POST.get("details", "")[:1000],
        camp_name=request.POST.get("camp_name", "")[:80], follow_up_date=timezone.localdate() + timedelta(days=1),
        owner=request.user, created=timezone.now())
    return JsonResponse({"ok": True, "message": f"Lead {lead.name} added.", "url": f"/crm/lead/{lead.id}/"})


@module_required("crm")
def detail(request, pk):
    lead = get_object_or_404(Lead, pk=pk)
    hs = HospitalSettings.get()
    templates = []
    for t in MessageTemplate.objects.filter(key__in=["lead_intro", "lead_package", "lead_followup", "no_show"]):
        msg = t.render(name=lead.name, hospital=hs.name, phone=hs.phone, doctor=str(lead.doctor or "our doctor"),
                       package=str(lead.package or "our health package"), department=str(lead.department or "our team"))
        templates.append({"name": t.name, "msg": msg, "wa": wa_link("91" + lead.mobile[-10:], msg)})
    return render(request, "crm/detail.html", {"lead": lead, "templates": templates, "outcomes": CallLog.OUTCOMES,
                                               "stages": Lead.STAGES, "doctors": Doctor.objects.all()})


@require_POST
@module_required("crm")
def log_call(request, pk):
    lead = get_object_or_404(Lead, pk=pk)
    outcome = request.POST.get("outcome")
    if outcome not in dict(CallLog.OUTCOMES):
        return JsonResponse({"ok": False, "error": "Pick an outcome"}, status=400)
    CallLog.objects.create(lead=lead, outcome=outcome, note=request.POST.get("note", "")[:250], user=request.user)
    fu = request.POST.get("follow_up_date")
    if fu:
        lead.follow_up_date = datetime.strptime(fu, "%Y-%m-%d").date()
    if lead.stage == "new":
        lead.stage = "contacted"
    if outcome == "booked":
        lead.stage = "booked_appt"
    if outcome == "not_interested":
        lead.stage = "lost"
    lead.save()
    return JsonResponse({"ok": True, "message": "Call logged."})


@module_required("crm")
def followups(request):
    today = timezone.localdate()
    open_qs = Lead.objects.exclude(stage__in=["converted", "lost"]).select_related("department", "package")
    return render(request, "crm/followups.html", {
        "today_list": open_qs.filter(follow_up_date=today), "overdue": open_qs.filter(follow_up_date__lt=today).order_by("follow_up_date")})


@module_required("crm")
def report(request):
    rows = []
    for key, label in Lead.SOURCES:
        qs = Lead.objects.filter(source=key)
        n = qs.count()
        appts = qs.filter(stage__in=["booked_appt", "visited", "converted"]).count()
        conv = qs.filter(stage="converted").count()
        rows.append({"label": label, "n": n, "appts": appts, "conv": conv, "pct": round(conv * 100 / n, 1) if n else 0})
    camps = (Lead.objects.filter(source="camp").values("camp_name")
             .annotate(n=Count("id"), appts=Count("id", filter=Q(stage__in=["booked_appt", "visited", "converted"])),
                       conv=Count("id", filter=Q(stage="converted"))).order_by("-n"))
    return render(request, "crm/report.html", {"rows": rows, "camps": camps})


# ---------------- Automations -----------------
@module_required("automations")
def automations(request):
    return render(request, "crm/automations.html", {
        "templates": MessageTemplate.objects.filter(is_automation=True),
        "log": AutomationLog.objects.all()[:40], "doctors": Doctor.objects.all()})


@require_POST
@module_required("automations")
def automation_toggle(request, pk):
    t = get_object_or_404(MessageTemplate, pk=pk)
    t.enabled = request.POST.get("enabled") == "true"
    t.save(update_fields=["enabled"])
    return JsonResponse({"ok": True, "message": f"{t.name} {'on' if t.enabled else 'off'}."})


@require_POST
@module_required("automations")
def automation_save(request, pk):
    t = get_object_or_404(MessageTemplate, pk=pk)
    body = request.POST.get("body", "").strip()
    if not body:
        return JsonResponse({"ok": False, "error": "Template cannot be empty"}, status=400)
    t.body = body[:2000]
    t.save(update_fields=["body"])
    return JsonResponse({"ok": True, "message": "Template saved."})


@require_POST
@module_required("automations")
def automation_run(request, key):
    """Runs one automation now (simulated) and returns the generated previews."""
    today = timezone.localdate()
    out = []
    t = get_object_or_404(MessageTemplate, key=key)
    if not t.enabled:
        return JsonResponse({"ok": False, "error": "Turn this automation on first."}, status=400)

    def s(name, mobile, **ctx):
        r = messaging.send(key, name, mobile, trigger="Run now", **ctx)
        if r:
            out.append({"to": name, **r})

    if key == "reminder":
        for a in Appointment.objects.filter(date=today + timedelta(days=1), status="booked").select_related("patient", "doctor")[:30]:
            s(a.patient.name, a.patient.mobile, doctor=a.doctor.name, date=a.date.strftime("%d-%m-%Y"), time=a.time.strftime("%I:%M %p") if a.time else "")
    elif key == "running_late":
        doctor = get_object_or_404(Doctor, id=request.POST.get("doctor"))
        mins = int(request.POST.get("minutes") or 30)
        for a in Appointment.objects.filter(date=today, doctor=doctor, status__in=["booked", "arrived"]).select_related("patient"):
            s(a.patient.name, a.patient.mobile, doctor=doctor.name, minutes=mins)
    elif key == "no_show":
        for a in Appointment.objects.filter(date__gte=today - timedelta(days=2), date__lte=today, status="no_show").select_related("patient", "doctor")[:30]:
            s(a.patient.name, a.patient.mobile, doctor=a.doctor.name)
    elif key == "follow_up":
        for a in Appointment.objects.filter(follow_up_date=today + timedelta(days=1)).select_related("patient", "doctor")[:30]:
            s(a.patient.name, a.patient.mobile, doctor=a.doctor.name, date=a.follow_up_date.strftime("%d-%m-%Y"))
    elif key == "post_discharge":
        d = today - timedelta(days=2)
        for adm in Admission.objects.filter(discharged_on__date=d).select_related("patient", "doctor")[:30]:
            s(adm.patient.name, adm.patient.mobile, doctor=adm.doctor.name if adm.doctor else "your doctor")
    elif key == "feedback":
        for a in Appointment.objects.filter(date=today, status="completed").select_related("patient", "doctor")[:30]:
            s(a.patient.name, a.patient.mobile, doctor=a.doctor.name)
    elif key == "package_reminder":
        for p in Patient.objects.filter(birthday__month=today.month, birthday__day=today.day)[:30]:
            s(p.name, p.mobile)
        if not out:
            for p in Patient.objects.filter(birthday__isnull=False).order_by("?")[:5]:
                s(p.name, p.mobile)
    elif key == "mis_summary":
        from mis.services import kpis
        k = kpis(today, today)
        hs = HospitalSettings.get()
        s("Owner", hs.whatsapp, opd=k["opd_total"], admissions=k["admissions"], occupancy=k["occupancy_pct"],
          collections=f"Rs {k['collections_total']:,}")
    elif key == "doc_review":
        from nabh.services import documents_due
        for d in documents_due()[:20]:
            s(d.owner, "9800000000", document=f"{d.doc_no} {d.title}", date=d.next_review_date.strftime("%d-%m-%Y"))
    elif key == "confirmation":
        for a in Appointment.objects.filter(date__gte=today, status="booked").order_by("-created").select_related("patient", "doctor")[:5]:
            s(a.patient.name, a.patient.mobile, doctor=a.doctor.name, date=a.date.strftime("%d-%m-%Y"),
              time=a.time.strftime("%I:%M %p") if a.time else "", appt_id=a.appt_id)
    return JsonResponse({"ok": True, "count": len(out), "items": out[:10],
                         "message": f"{len(out)} message(s) generated (simulated - nothing was sent)."})
