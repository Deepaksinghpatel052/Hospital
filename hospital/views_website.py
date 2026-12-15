from datetime import datetime, timedelta

from django.contrib import messages
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.models import HospitalSettings
from core.utils import wa_link
from crm import messaging
from crm.models import Lead

from .forms import BookingDetailsForm, EnquiryForm
from .models import Appointment, Department, Doctor, FAQ, HealthPackage, Review, Banner
from .services import BookingError, book, find_or_create_patient, free_slots, next_available


def home(request):
    return render(request, "website/home.html", {
        "departments": Department.objects.all(),
        "doctors": Doctor.objects.filter(active=True).select_related("department")[:8],
        "packages": HealthPackage.objects.all()[:3],
        "reviews": Review.objects.all()[:3],
        "faqs": FAQ.objects.all()[:5],
        "banner": Banner.objects.filter(active=True).first(),
        "enquiry_form": EnquiryForm(initial={"kind": "callback"}),
    })


def departments(request):
    return render(request, "website/departments.html", {"departments": Department.objects.all()})


def department_detail(request, slug):
    d = get_object_or_404(Department, slug=slug)
    return render(request, "website/department_detail.html", {"dept": d, "doctors": d.doctors.filter(active=True)})


def doctors(request):
    qs = Doctor.objects.filter(active=True).select_related("department").prefetch_related("schedules")
    f = {k: request.GET.get(k, "") for k in ("department", "day", "language", "gender", "q")}
    if f["department"]:
        qs = qs.filter(department__slug=f["department"])
    if f["day"].isdigit():
        qs = qs.filter(schedules__weekday=int(f["day"])).distinct()
    if f["language"]:
        qs = qs.filter(languages__icontains=f["language"])
    if f["gender"] in ("M", "F"):
        qs = qs.filter(gender=f["gender"])
    if f["q"]:
        qs = qs.filter(Q(name__icontains=f["q"]) | Q(department__name__icontains=f["q"]))
    return render(request, "website/doctors.html", {
        "doctors": qs, "f": f, "departments": Department.objects.all(),
        "languages": ["English", "Hindi", "Telugu", "Urdu", "Tamil", "Kannada"],
        "days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]})


def doctor_detail(request, slug):
    d = get_object_or_404(Doctor, slug=slug)
    nd, nt = next_available(d)
    return render(request, "website/doctor_detail.html", {"doctor": d, "next_date": nd, "next_time": nt})


def packages(request):
    return render(request, "website/packages.html", {"packages": HealthPackage.objects.all(),
                                                      "enquiry_form": EnquiryForm(initial={"kind": "enquiry"})})


def contact(request):
    return render(request, "website/contact.html", {"enquiry_form": EnquiryForm(initial={"kind": "enquiry"}),
                                                     "faqs": FAQ.objects.all()})


@require_POST
def enquiry(request):
    form = EnquiryForm(request.POST)
    if not form.is_valid():
        return JsonResponse({"ok": False, "errors": form.errors}, status=400)
    c = form.cleaned_data
    lead = Lead.objects.create(
        name=c["name"], mobile=c["mobile"], source="callback" if c["kind"] == "callback" else "website",
        enquiry_type=c.get("enquiry_type") or ("package" if c.get("package") else "consultation"),
        department=c.get("department"), package=c.get("package"), details=c.get("message", ""),
        follow_up_date=timezone.localdate(), created=timezone.now())
    return JsonResponse({"ok": True, "message": f"Thank you, {lead.name}. Our team will call you shortly (request #{lead.id})."})


# ---- booking ----
def book_page(request):
    return render(request, "website/book.html", {
        "departments": Department.objects.all(),
        "pre_doctor": Doctor.objects.filter(slug=request.GET.get("doctor", "")).first(),
        "pre_dept": request.GET.get("department", ""),
        "form": BookingDetailsForm()})


def api_doctors(request):
    qs = Doctor.objects.filter(active=True, department__slug=request.GET.get("department", ""))
    return JsonResponse({"doctors": [{"id": d.id, "name": d.name, "slug": d.slug, "initials": d.initials,
                                      "qual": d.qualifications, "days": d.opd_days_text, "fee": d.consultation_fee}
                                     for d in qs.prefetch_related("schedules")]})


def api_days(request):
    d = get_object_or_404(Doctor, id=request.GET.get("doctor"))
    today = timezone.localdate()
    out = []
    for i in range(14):
        day = today + timedelta(days=i)
        n = len(free_slots(d, day))
        out.append({"date": day.isoformat(), "label": day.strftime("%a"), "dm": day.strftime("%d %b"), "free": n})
    return JsonResponse({"days": out})


def api_slots(request):
    d = get_object_or_404(Doctor, id=request.GET.get("doctor"))
    try:
        day = datetime.strptime(request.GET.get("date", ""), "%Y-%m-%d").date()
    except ValueError:
        return JsonResponse({"slots": []})
    return JsonResponse({"slots": [{"value": t.strftime("%H:%M"), "label": t.strftime("%I:%M %p")} for t in free_slots(d, day)]})


@require_POST
def book_submit(request):
    form = BookingDetailsForm(request.POST)
    doctor = Doctor.objects.filter(id=request.POST.get("doctor")).first()
    try:
        day = datetime.strptime(request.POST.get("date", ""), "%Y-%m-%d").date()
    except ValueError:
        day = None
    if not form.is_valid() or not doctor or not day:
        return JsonResponse({"ok": False, "errors": form.errors or {"__all__": ["Choose doctor, date and time."]}}, status=400)
    c = form.cleaned_data
    patient, _ = find_or_create_patient(c["name"], c["mobile"], c["age"], c["gender"])
    try:
        a = book(doctor, day, request.POST.get("slot", ""), patient, source="online", visit_type=c["visit_type"])
    except (BookingError, ValueError) as e:
        return JsonResponse({"ok": False, "errors": {"__all__": [str(e)]}}, status=409)
    messaging.send("confirmation", patient.name, patient.mobile, trigger="Website booking",
                   doctor=doctor.name, date=a.date.strftime("%d-%m-%Y"), time=a.time.strftime("%I:%M %p"), appt_id=a.appt_id)
    request.session["last_appt"] = a.appt_id
    return JsonResponse({"ok": True, "redirect": f"/book/done/{a.appt_id}/"})


def book_done(request, appt_id):
    a = get_object_or_404(Appointment, appt_id=appt_id)
    if request.session.get("last_appt") != appt_id and not request.user.is_authenticated:
        return redirect("website:home")
    hs = HospitalSettings.get()
    msg = (f"Hello {a.patient.name}, your appointment at {hs.name} is confirmed.\n"
           f"ID: {a.appt_id}\nDoctor: {a.doctor.name} ({a.department.name})\nDate: {a.date:%d-%m-%Y}  Time: {a.time:%I:%M %p}\n"
           f"Please arrive 15 minutes early. Call {hs.phone} for help.")
    token_time = (datetime.combine(a.date, a.time) - timedelta(minutes=15)).time()
    return render(request, "website/book_done.html", {"a": a, "wa_msg": msg, "token_time": token_time,
                                                       "wa": wa_link("91" + a.patient.mobile, msg)})


def book_ics(request, appt_id):
    a = get_object_or_404(Appointment, appt_id=appt_id)
    hs = HospitalSettings.get()
    start = timezone.make_aware(datetime.combine(a.date, a.time)).astimezone(timezone.utc)
    end = start + timedelta(minutes=a.doctor.slot_minutes)
    ics = "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//HospitalSuiteDemo//EN", "BEGIN:VEVENT",
        f"UID:{a.appt_id}@hospital-demo", f"DTSTAMP:{timezone.now().astimezone(timezone.utc):%Y%m%dT%H%M%SZ}",
        f"DTSTART:{start:%Y%m%dT%H%M%SZ}", f"DTEND:{end:%Y%m%dT%H%M%SZ}",
        f"SUMMARY:Appointment with {a.doctor.name}", f"LOCATION:{hs.name}\\, {hs.city}",
        f"DESCRIPTION:Appointment ID {a.appt_id}", "END:VEVENT", "END:VCALENDAR", ""])
    resp = HttpResponse(ics, content_type="text/calendar")
    resp["Content-Disposition"] = f'attachment; filename="{a.appt_id}.ics"'
    return resp


def book_demo_confirmation(request):
    """Used by the tour: opens the confirmation page of the latest online booking."""
    a = (Appointment.objects.filter(source__in=["online", "ai"], date__gte=timezone.localdate(), status="booked")
         .order_by("-id").first())
    if not a:
        return redirect("website:book")
    request.session["last_appt"] = a.appt_id
    return redirect("website:book_done", appt_id=a.appt_id)
