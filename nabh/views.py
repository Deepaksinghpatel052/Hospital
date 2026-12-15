from datetime import date, datetime, timedelta

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.models import HospitalSettings
from core.permissions import module_required
from core.utils import render_pdf, validate_upload

from .forms import AuditForm, CAPAForm, DocumentForm, FindingForm, IncidentForm
from .models import (CAPA, AuditFinding, Chapter, ControlledDocument, DocumentVersion, Evidence, Incident, Indicator,
                     IndicatorValue, InternalAudit, Requirement)
from .services import chapter_readiness, documents_due, overall_readiness, overdue_capas


@module_required("nabh")
def dashboard(request):
    hs = HospitalSettings.get()
    today = timezone.localdate()
    chapters = [chapter_readiness(c) for c in Chapter.objects.prefetch_related("requirements")]
    overdue = Requirement.objects.exclude(status="compliant").filter(due_date__lt=today).select_related("chapter")
    owners = (Requirement.objects.exclude(status="compliant").values("owner_person", "owner_department")
              .annotate(n=Count("id"), late=Count("id", filter=Q(due_date__lt=today))).order_by("-n")[:8])
    return render(request, "nabh/dashboard.html", {
        "overall": overall_readiness(), "chapters": chapters, "overdue": overdue[:8], "overdue_n": overdue.count(),
        "owners": owners, "days_left": (hs.nabh_assessment_date - today).days if hs.nabh_assessment_date else None,
        "docs_due": documents_due().count(), "capa_overdue": overdue_capas().count(),
        "open_incidents": Incident.objects.exclude(status="closed").count()})


@module_required("nabh")
def checklist(request, code):
    ch = get_object_or_404(Chapter, code=code)
    status = request.GET.get("status", "")
    reqs = ch.requirements.prefetch_related("evidence")
    if status:
        reqs = reqs.filter(status=status)
    return render(request, "nabh/checklist.html", {"ch": ch, "reqs": reqs, "r": chapter_readiness(ch),
                                                   "chapters": Chapter.objects.all(), "statuses": Requirement.STATUS,
                                                   "status": status, "today": timezone.localdate()})


@require_POST
@module_required("nabh")
def requirement_update(request, pk):
    r = get_object_or_404(Requirement, pk=pk)
    st = request.POST.get("status")
    if st and st in dict(Requirement.STATUS):
        r.status = st
    if "comments" in request.POST:
        r.comments = request.POST["comments"][:2000]
    if request.POST.get("due_date"):
        r.due_date = datetime.strptime(request.POST["due_date"], "%Y-%m-%d").date()
    r.save()
    return JsonResponse({"ok": True, "message": "Saved.", "pct": chapter_readiness(r.chapter)["pct"], "overall": overall_readiness()})


@require_POST
@module_required("nabh")
def evidence_upload(request, pk):
    r = get_object_or_404(Requirement, pk=pk)
    f = request.FILES.get("file")
    try:
        if not f:
            raise ValidationError("Choose a file.")
        validate_upload(f)
    except ValidationError as e:
        return JsonResponse({"ok": False, "error": e.messages[0]}, status=400)
    ev = Evidence.objects.create(requirement=r, file=f, note=request.POST.get("note", "")[:150])
    return JsonResponse({"ok": True, "message": "Evidence uploaded.", "url": ev.file.url, "name": f.name})


@module_required("nabh")
def checklist_import(request):
    """Excel columns: Chapter code | Code | Requirement | Owner department | Owner | Due date (dd-mm-yyyy)."""
    if request.method == "POST":
        f = request.FILES.get("file")
        try:
            if not f:
                raise ValidationError("Choose an .xlsx file.")
            validate_upload(f, [".xlsx"])
            from openpyxl import load_workbook
            ws = load_workbook(f, read_only=True, data_only=True).active
            n = 0
            for i, row in enumerate(ws.iter_rows(values_only=True)):
                if i == 0 or not row or not row[0]:
                    continue
                ch = Chapter.objects.filter(code=str(row[0]).strip().upper()).first()
                if not ch:
                    continue
                due = row[5] if len(row) > 5 else None
                if isinstance(due, str):
                    try:
                        due = datetime.strptime(due, "%d-%m-%Y").date()
                    except ValueError:
                        due = None
                elif isinstance(due, datetime):
                    due = due.date()
                Requirement.objects.update_or_create(chapter=ch, code=str(row[1]).strip(), defaults={
                    "summary": str(row[2] or "")[:300], "owner_department": str(row[3] or "Quality")[:60],
                    "owner_person": str(row[4] or "Quality manager")[:60], "due_date": due})
                n += 1
            messages.success(request, f"{n} checklist items imported.")
        except ValidationError as e:
            messages.error(request, e.messages[0])
        except Exception:
            messages.error(request, "Could not read that file. Use the template columns shown on the page.")
        return redirect("nabh:checklist_import")
    return render(request, "nabh/checklist_import.html", {"chapters": Chapter.objects.all()})


@module_required("nabh")
def documents(request):
    tab = request.GET.get("tab", "all")
    qs = ControlledDocument.objects.filter(is_current=True)
    today = timezone.localdate()
    if tab == "due":
        qs = documents_due()
    elif tab == "overdue":
        qs = qs.filter(next_review_date__lt=today)
    return render(request, "nabh/documents.html", {"docs": qs, "tab": tab, "form": DocumentForm(),
                                                   "due_n": documents_due().count(),
                                                   "overdue_n": ControlledDocument.objects.filter(is_current=True, next_review_date__lt=today).count()})


@require_POST
@module_required("nabh")
def document_add(request):
    form = DocumentForm(request.POST, request.FILES)
    if form.is_valid():
        d = form.save()
        DocumentVersion.objects.create(document=d, version=d.version, change_note="First issue", date=d.effective_date)
        messages.success(request, f"{d.doc_no} added.")
    else:
        messages.error(request, "Please check the document form: " + "; ".join(f"{k}: {v[0]}" for k, v in form.errors.items()))
    return redirect("nabh:documents")


@module_required("nabh")
def document_detail(request, pk):
    d = get_object_or_404(ControlledDocument, pk=pk)
    if request.method == "POST":
        v = request.POST.get("version", "").strip()
        note = request.POST.get("change_note", "").strip()
        if not v or not note:
            messages.error(request, "Version and change note are required.")
        else:
            today = timezone.localdate()
            f = request.FILES.get("file")
            if f:
                try:
                    validate_upload(f)
                    d.file = f
                except ValidationError as e:
                    messages.error(request, e.messages[0])
                    return redirect("nabh:document", pk=pk)
            DocumentVersion.objects.create(document=d, version=v, change_note=note[:200], date=today)
            d.version, d.effective_date, d.approval_status = v, today, "approved"
            d.next_review_date = today + timedelta(days=365)
            d.save()
            messages.success(request, f"Version {v} issued. Next review on {d.next_review_date:%d-%m-%Y}.")
        return redirect("nabh:document", pk=pk)
    return render(request, "nabh/document_detail.html", {"d": d})


@module_required("nabh")
def audits(request):
    if request.method == "POST":
        form = AuditForm(request.POST)
        if form.is_valid():
            a = form.save()
            messages.success(request, "Audit scheduled.")
            return redirect("nabh:audit", pk=a.pk)
        messages.error(request, "Please fill all audit fields.")
    return render(request, "nabh/audits.html", {"audits": InternalAudit.objects.annotate(nf=Count("findings")),
                                                "form": AuditForm()})


@module_required("nabh")
def audit_detail(request, pk):
    a = get_object_or_404(InternalAudit, pk=pk)
    if request.method == "POST":
        if request.POST.get("form") == "status":
            a.status = request.POST.get("status", a.status)
            a.save()
        else:
            form = FindingForm(request.POST)
            if form.is_valid():
                f = form.save(commit=False)
                f.audit = a
                f.save()
                messages.success(request, "Finding added. Now raise a CAPA for it.")
        return redirect("nabh:audit", pk=pk)
    return render(request, "nabh/audit_detail.html", {"a": a, "form": FindingForm(), "capa_form": CAPAForm(),
                                                      "checklist": [x for x in a.checklist.splitlines() if x.strip()],
                                                      "statuses": InternalAudit.STATUS})


@module_required("nabh")
def capas(request):
    tab = request.GET.get("tab", "open")
    qs = CAPA.objects.select_related("finding__audit", "incident")
    if tab == "open":
        qs = qs.exclude(status="closed")
    elif tab == "overdue":
        qs = overdue_capas()
    elif tab == "closed":
        qs = qs.filter(status="closed")
    return render(request, "nabh/capas.html", {"capas": qs, "tab": tab, "overdue_n": overdue_capas().count()})


@require_POST
@module_required("nabh")
def capa_create(request):
    form = CAPAForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Please fill the CAPA form: " + "; ".join(f"{k}: {v[0]}" for k, v in form.errors.items()))
        return redirect(request.POST.get("back") or "nabh:capas")
    c = form.save(commit=False)
    c.finding = AuditFinding.objects.filter(id=request.POST.get("finding") or 0).first()
    c.incident = Incident.objects.filter(id=request.POST.get("incident") or 0).first()
    c.save()
    messages.success(request, f"CAPA '{c.title}' raised and assigned to {c.owner}.")
    return redirect("nabh:capas")


@require_POST
@module_required("nabh")
def capa_update(request, pk):
    c = get_object_or_404(CAPA, pk=pk)
    st = request.POST.get("status")
    f = request.FILES.get("file")
    if f:
        try:
            validate_upload(f)
        except ValidationError as e:
            return JsonResponse({"ok": False, "error": e.messages[0]}, status=400)
        c.closure_evidence = f
    if st == "closed" and not (c.closure_evidence or f):
        return JsonResponse({"ok": False, "error": "Upload closure evidence before closing the CAPA."}, status=400)
    if st in dict(CAPA.STATUS):
        c.status = st
        c.closed_on = timezone.localdate() if st == "closed" else None
    c.save()
    return JsonResponse({"ok": True, "message": f"CAPA {c.get_status_display().lower()}."})


@module_required("nabh")
def incidents(request):
    if request.method == "POST":
        form = IncidentForm(request.POST)
        if form.is_valid():
            i = form.save()
            messages.success(request, f"Incident #{i.id} reported. The quality team will investigate.")
            return redirect("nabh:incident", pk=i.pk)
        messages.error(request, "Please complete all incident fields.")
    return render(request, "nabh/incidents.html", {"incidents": Incident.objects.annotate(nc=Count("capas")),
                                                   "form": IncidentForm()})


@module_required("nabh")
def incident_detail(request, pk):
    i = get_object_or_404(Incident, pk=pk)
    if request.method == "POST":
        i.investigation = request.POST.get("investigation", "")[:3000]
        i.status = request.POST.get("status", i.status)
        i.save()
        messages.success(request, "Investigation saved.")
        return redirect("nabh:incident", pk=pk)
    return render(request, "nabh/incident_detail.html", {"i": i, "capa_form": CAPAForm(), "statuses": Incident.STATUS})


@module_required("nabh")
def indicators(request):
    if request.method == "POST":
        try:
            month = datetime.strptime(request.POST.get("month", ""), "%Y-%m").date()
        except ValueError:
            messages.error(request, "Choose a month.")
            return redirect("nabh:indicators")
        n = 0
        for ind in Indicator.objects.all():
            v = request.POST.get(f"ind_{ind.id}", "").strip()
            if v:
                try:
                    IndicatorValue.objects.update_or_create(indicator=ind, month=month, defaults={"value": float(v)})
                    n += 1
                except ValueError:
                    messages.error(request, f"{ind.name}: not a number.")
        messages.success(request, f"{n} values saved for {month:%b %Y}.")
        return redirect("nabh:indicators")
    inds = []
    for ind in Indicator.objects.prefetch_related("values"):
        vals = list(ind.values.all())[-12:]
        last = vals[-1].value if vals else None
        inds.append({"ind": ind, "labels": [v.month.strftime("%b %y") for v in vals], "data": [v.value for v in vals],
                     "last": last, "ok": ind.on_target(last) if last is not None else None})
    return render(request, "nabh/indicators.html", {"inds": inds, "this_month": timezone.localdate().strftime("%Y-%m")})


@module_required("nabh")
def report_pdf(request):
    hs = HospitalSettings.get()
    ctx = {"H": hs, "overall": overall_readiness(),
           "chapters": [chapter_readiness(c) for c in Chapter.objects.prefetch_related("requirements")],
           "gaps": Requirement.objects.exclude(status="compliant").select_related("chapter").order_by("chapter__order", "due_date")[:60],
           "docs": documents_due(), "capas": CAPA.objects.exclude(status="closed"), "now": timezone.localtime(),
           "today": timezone.localdate()}
    resp = HttpResponse(render_pdf("nabh/report_pdf.html", ctx), content_type="application/pdf")
    resp["Content-Disposition"] = 'inline; filename="mock-assessment-report.pdf"'
    return resp


@module_required("nabh")
def checklist_template(request):
    from django.conf import settings
    path = settings.BASE_DIR / "sample_data" / "nabh_checklist_template.xlsx"
    if not path.exists():
        return HttpResponse("Run seed_demo to create the template.", status=404)
    resp = HttpResponse(path.read_bytes(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    resp["Content-Disposition"] = 'attachment; filename="nabh_checklist_template.xlsx"'
    return resp
