import os
import uuid
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from config import demo_config as C
from core.models import HospitalSettings
from core.permissions import module_required
from core.utils import render_pdf, validate_upload, wa_link
from hospital.models import Department

from . import importer
from .models import ImportBatch, ImportMapping, TPAClaim
from .services import KPI_HELP, charts, exceptions, kpis, period


def _filters(request):
    key = request.GET.get("range", "today")
    start, end = period(key, request.GET.get("start"), request.GET.get("end"))
    dept = Department.objects.filter(id=request.GET.get("dept") or 0).first()
    return key, start, end, dept


@module_required("mis")
def dashboard(request):
    key, start, end, dept = _filters(request)
    return render(request, "mis/dashboard.html", {
        "k": kpis(start, end, dept), "range": key, "start": start, "end": end, "dept": dept,
        "departments": Department.objects.all(), "help": KPI_HELP, "exceptions": exceptions(start, end),
        "targets": C.KPI_TARGETS, "qs": request.GET.urlencode()})


@module_required("mis")
def chart_data(request):
    key, start, end, dept = _filters(request)
    return JsonResponse(charts(start, end, dept))


@module_required("mis")
def summary_pdf(request):
    key, start, end, dept = _filters(request)
    pdf = render_pdf("mis/summary_pdf.html", {"k": kpis(start, end, dept), "start": start, "end": end, "H": HospitalSettings.get(),
                                               "exceptions": exceptions(start, end), "now": timezone.localtime()})
    resp = HttpResponse(pdf, content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="daily-summary-{end:%d-%m-%Y}.pdf"'
    return resp


@module_required("mis")
def summary_preview(request):
    today = timezone.localdate()
    k = kpis(today - timezone.timedelta(days=1), today - timezone.timedelta(days=1))
    hs = HospitalSettings.get()
    from core.templatetags.demo_tags import inr
    msg = (f"Good morning! {hs.name} - yesterday ({(today - timezone.timedelta(days=1)):%d-%m-%Y}):\n"
           f"• OPD visits: {k['opd_total']} ({k['opd_new']} new)\n• Admissions: {k['admissions']}, discharges: {k['discharges']}\n"
           f"• Bed occupancy now: {k['occupancy_now']}%\n• Collections: {inr(k['collections_total'])}\n"
           f"• No-shows: {k['no_show_pct']}%\n• New enquiries: {k['enquiries']}\nFull report: open the MIS dashboard.")
    return JsonResponse({"message": msg, "wa": wa_link(hs.whatsapp, msg)})


@module_required("mis")
def tpa_claims(request):
    today = timezone.localdate()
    claims = TPAClaim.objects.filter(status__in=["pending", "query"]).order_by("submitted_on")
    for c in claims:
        c.age = (today - c.submitted_on).days
    return render(request, "mis/tpa.html", {"claims": claims, "limit": C.TPA_CLAIM_AGEING_DAYS})


# ----------- Import from HIS / Excel -----------
UPLOAD_DIR = Path(settings.MEDIA_ROOT) / "imports"


@module_required("mis")
def import_start(request):
    if request.method == "POST":
        f = request.FILES.get("file")
        report = request.POST.get("report_type")
        if report not in importer.FIELDS or not f:
            messages.error(request, "Choose a report type and a file.")
            return redirect("mis:import")
        try:
            validate_upload(f, C.IMPORT_ALLOWED_EXT)
        except ValidationError as e:
            messages.error(request, e.messages[0])
            return redirect("mis:import")
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        name = f"{uuid.uuid4().hex}{os.path.splitext(f.name)[1].lower()}"
        with open(UPLOAD_DIR / name, "wb") as out:
            for ch in f.chunks():
                out.write(ch)
        request.session["import"] = {"file": name, "orig": f.name, "report": report}
        return redirect("mis:import_map")
    samples = sorted(p.name for p in (settings.BASE_DIR / "sample_data").glob("*") if p.suffix in (".csv", ".xlsx"))
    return render(request, "mis/import_start.html", {"reports": ImportMapping.REPORTS, "batches": ImportBatch.objects.all()[:10],
                                                     "samples": samples})


@module_required("mis")
def import_sample(request, name):
    path = settings.BASE_DIR / "sample_data" / os.path.basename(name)
    if not path.exists():
        return HttpResponse(status=404)
    resp = HttpResponse(path.read_bytes(), content_type="application/octet-stream")
    resp["Content-Disposition"] = f'attachment; filename="{path.name}"'
    return resp


@module_required("mis")
def import_map(request):
    info = request.session.get("import")
    if not info:
        return redirect("mis:import")
    path = UPLOAD_DIR / info["file"]
    try:
        headers, rows = importer.read_rows(path)
    except Exception:
        messages.error(request, "Could not read that file. Please upload a CSV or XLSX export.")
        return redirect("mis:import")
    report = info["report"]
    saved = ImportMapping.objects.filter(report_type=report).first()
    mapping = saved.mapping if saved else {}
    if not mapping or any(v and v not in headers for v in mapping.values()):
        mapping = importer.guess_mapping(report, headers)  # saved mapping doesn't fit this file
    if request.method == "POST":
        mapping = {k: request.POST.get(k, "") for k, _, _ in importer.FIELDS[report]}
        ImportMapping.objects.update_or_create(report_type=report, defaults={"mapping": mapping})
        validated = importer.validate(report, rows, mapping)
        if request.POST.get("do") == "import":
            n = importer.do_import(report, validated)
            skipped = sum(1 for v in validated if v[2])
            ImportBatch.objects.create(report_type=report, filename=info["orig"], rows_imported=n, rows_skipped=skipped)
            os.remove(path)
            request.session.pop("import", None)
            messages.success(request, f"Imported {n} rows ({skipped} skipped). The dashboard is updated.")
            return redirect("mis:dashboard")
        return render(request, "mis/import_map.html", {
            "info": info, "headers": headers, "fields": importer.FIELDS[report], "mapping": mapping,
            "preview": [(i, rows[i - 2], e) for i, c, e in validated[:25]], "ok": sum(1 for v in validated if not v[2]),
            "bad": sum(1 for v in validated if v[2]), "total": len(rows), "validated": True, "saved": True})
    return render(request, "mis/import_map.html", {"info": info, "headers": headers, "fields": importer.FIELDS[report],
                                                   "mapping": mapping, "total": len(rows), "saved": bool(saved)})
