"""Booking, slots, tokens and bed logic, shared by website, front desk, AI assistant and tests."""
from datetime import date, datetime, time, timedelta

from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone

from .models import Appointment, Bed, Doctor, DoctorLeave, Holiday, Patient


class BookingError(Exception):
    pass


def doctor_available_on(doctor, day):
    if Holiday.objects.filter(date=day).exists():
        return False
    if DoctorLeave.objects.filter(doctor=doctor, date_from__lte=day, date_to__gte=day).exists():
        return False
    return doctor.schedules.filter(weekday=day.weekday()).exists()


def all_slots(doctor, day):
    slots = []
    if not doctor_available_on(doctor, day):
        return slots
    for s in doctor.schedules.filter(weekday=day.weekday()):
        t = datetime.combine(day, s.start_time)
        end = datetime.combine(day, s.end_time)
        while t + timedelta(minutes=doctor.slot_minutes) <= end:
            slots.append(t.time())
            t += timedelta(minutes=doctor.slot_minutes)
    return slots


def free_slots(doctor, day):
    taken = set(Appointment.objects.filter(doctor=doctor, date=day).exclude(status="cancelled")
                .values_list("time", flat=True))
    now = timezone.localtime()
    out = []
    for t in all_slots(doctor, day):
        if t in taken:
            continue
        if day == now.date() and t <= now.time():
            continue
        out.append(t)
    return out


def next_available(doctor, days=14):
    today = timezone.localdate()
    for i in range(days):
        d = today + timedelta(days=i)
        fs = free_slots(doctor, d)
        if fs:
            return d, fs[0]
    return None, None


def find_or_create_patient(name, mobile, age=None, gender="M"):
    mobile = "".join(ch for ch in str(mobile) if ch.isdigit())[-10:]
    p = Patient.objects.filter(mobile=mobile).first()
    if p:
        return p, False
    p = Patient.objects.create(uhid="TMP", name=name.strip(), mobile=mobile, age=age or None, gender=gender or "M")
    p.uhid = f"NVH{100000 + p.id}"
    p.save(update_fields=["uhid"])
    return p, True


def _next_appt_id():
    last = Appointment.objects.aggregate(m=Max("id"))["m"] or 0
    return f"AP{timezone.localdate():%y%m}{last + 1:05d}"


def book(doctor, day, slot, patient, source="online", visit_type="new"):
    if isinstance(slot, str):
        slot = datetime.strptime(slot, "%H:%M").time()
    if slot not in free_slots(doctor, day):
        raise BookingError("That slot is no longer free. Please pick another time.")
    try:
        with transaction.atomic():
            a = Appointment.objects.create(appt_id="TMP", patient=patient, doctor=doctor, department=doctor.department,
                                           date=day, time=slot, source=source, visit_type=visit_type,
                                           fee=doctor.consultation_fee)
            a.appt_id = f"AP{a.id:06d}"
            a.save(update_fields=["appt_id"])
    except IntegrityError:
        raise BookingError("That slot was just taken. Please pick another time.")
    return a


def issue_token(appt):
    if appt.token_no:
        return appt.token_no
    last = Appointment.objects.filter(doctor=appt.doctor, date=appt.date).aggregate(m=Max("token_no"))["m"] or 0
    appt.token_no = last + 1
    appt.save(update_fields=["token_no"])
    return appt.token_no


def set_status(appt, status):
    if not appt.can_move_to(status):
        raise BookingError(f"Cannot move from {appt.get_status_display()} to {dict(Appointment.STATUS)[status]}.")
    appt.status = status
    now = timezone.now()
    fields = ["status"]
    if status == "arrived":
        appt.arrived_at = now
        fields.append("arrived_at")
        issue_token(appt)
    if status == "completed":
        appt.completed_at = now
        fields.append("completed_at")
    appt.save(update_fields=fields)
    return appt


def occupancy(ward=None):
    qs = Bed.objects.exclude(status="blocked")
    if ward:
        qs = qs.filter(ward=ward)
    total = qs.count()
    occ = qs.filter(status="occupied").count()
    return {"total": total, "occupied": occ, "pct": round(occ * 100 / total, 1) if total else 0}
