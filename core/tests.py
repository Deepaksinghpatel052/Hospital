"""Tests for the demo's key business rules. Run: python manage.py test"""
from datetime import date, datetime, time, timedelta
from io import StringIO
from pathlib import Path
import tempfile

from django.contrib.auth.models import Group, User
from django.test import TestCase, override_settings
from django.utils import timezone

from assistant import engine
from assistant.models import ChatSession, KnowledgeDoc
from config import demo_config as C
from core.models import HospitalSettings
from core.templatetags.demo_tags import inr, inr_short
from crm.models import Lead, MessageTemplate
from hospital.models import Admission, Appointment, Bed, Department, Doctor, DoctorLeave, DoctorSchedule, Holiday, Patient, Ward
from hospital.services import BookingError, book, find_or_create_patient, free_slots, issue_token, occupancy, set_status
from mis import importer
from mis.models import Collection
from mis.services import kpis
from nabh.models import CAPA, Chapter, ControlledDocument, Requirement
from nabh.services import chapter_readiness, documents_due, overall_readiness, overdue_capas


def next_weekday(wd):
    d = timezone.localdate() + timedelta(days=1)
    while d.weekday() != wd:
        d += timedelta(days=1)
    return d


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        HospitalSettings.objects.create()
        for key, label, username, *_ in C.ROLES:
            if username:
                g, _ = Group.objects.get_or_create(name=key)
                u = User.objects.create_user(username, password=C.DEMO_PASSWORD, is_superuser=(key == "admin"), is_staff=(key == "admin"))
                if key != "admin":
                    u.groups.add(g)
        cls.dept = Department.objects.create(name="Cardiology", icon="heart")
        cls.doc = Doctor.objects.create(name="Dr. Test One", department=cls.dept, gender="M", qualifications="MBBS", slot_minutes=15)
        for wd in range(7):
            DoctorSchedule.objects.create(doctor=cls.doc, weekday=wd, start_time=time(10, 0), end_time=time(11, 0))
        cls.day = next_weekday(2)
        cls.patient, _ = find_or_create_patient("Ravi Rao", "9800000001", 40, "M")
        MessageTemplate.objects.create(key="confirmation", name="Confirmation", body="Hi {name} {appt_id}")
        MessageTemplate.objects.create(key="no_show", name="No-show", body="Hi {name}")
        MessageTemplate.objects.create(key="feedback", name="Feedback", body="Hi {name}")
        MessageTemplate.objects.create(key="follow_up", name="Follow-up", body="Hi {name} {date}")

    def login(self, role):
        self.client.post(f"/demo/role/{role}/")


class SlotBookingTests(Base):
    def test_slots_from_schedule(self):
        self.assertEqual(len(free_slots(self.doc, self.day)), 4)

    def test_no_double_booking(self):
        book(self.doc, self.day, "10:00", self.patient)
        self.assertNotIn(time(10, 0), free_slots(self.doc, self.day))
        with self.assertRaises(BookingError):
            book(self.doc, self.day, "10:00", self.patient)

    def test_cancelled_slot_is_free_again(self):
        a = book(self.doc, self.day, "10:15", self.patient)
        a.status = "cancelled"
        a.save()
        self.assertIn(time(10, 15), free_slots(self.doc, self.day))

    def test_leave_and_holiday_block_slots(self):
        DoctorLeave.objects.create(doctor=self.doc, date_from=self.day, date_to=self.day)
        self.assertEqual(free_slots(self.doc, self.day), [])
        other = self.day + timedelta(days=1)
        Holiday.objects.create(date=other, name="Holiday")
        self.assertEqual(free_slots(self.doc, other), [])

    def test_duplicate_patient_by_mobile(self):
        p, created = find_or_create_patient("Ravi R", "+91 98000 00001")
        self.assertFalse(created)
        self.assertEqual(p.id, self.patient.id)

    def test_website_booking_endpoint(self):
        r = self.client.post("/book/submit/", {"doctor": self.doc.id, "date": self.day.isoformat(), "slot": "10:30",
                                              "name": "Sita", "mobile": "9876543210", "age": 30, "gender": "F", "visit_type": "new"})
        self.assertEqual(r.status_code, 200, r.content)
        a = Appointment.objects.get(date=self.day, time=time(10, 30))
        self.assertEqual(a.source, "online")
        r2 = self.client.get(r.json()["redirect"])
        self.assertContains(r2, a.appt_id)
        self.assertContains(r2, "wa.me")


class OPDTests(Base):
    def test_token_sequence(self):
        a1 = book(self.doc, self.day, "10:00", self.patient)
        p2, _ = find_or_create_patient("Second", "9800000002")
        a2 = book(self.doc, self.day, "10:15", p2)
        self.assertEqual(issue_token(a1), 1)
        self.assertEqual(issue_token(a2), 2)
        self.assertEqual(issue_token(a1), 1)  # idempotent

    def test_status_flow(self):
        a = book(self.doc, self.day, "10:00", self.patient)
        with self.assertRaises(BookingError):
            set_status(a, "completed")  # can't skip steps
        set_status(a, "arrived")
        self.assertEqual(a.token_no, 1)
        set_status(a, "in_consultation")
        set_status(a, "completed")
        self.assertIsNotNone(a.completed_at)

    def test_status_ajax_requires_role(self):
        a = book(self.doc, self.day, "10:00", self.patient)
        r = self.client.post(f"/opd/{a.id}/status/", {"status": "arrived"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(r.status_code, 401)
        self.login("frontdesk")
        r = self.client.post(f"/opd/{a.id}/status/", {"status": "arrived"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(r.json()["token"], 1)


class BedTests(Base):
    def setUp(self):
        self.ward = Ward.objects.create(name="ICU", ward_type="ICU")
        self.beds = [Bed.objects.create(ward=self.ward, number=f"B{i}") for i in range(4)]

    def test_occupancy_excludes_blocked(self):
        self.beds[0].status = "occupied"
        self.beds[0].save()
        self.beds[3].status = "blocked"
        self.beds[3].save()
        o = occupancy()
        self.assertEqual((o["occupied"], o["total"]), (1, 3))
        self.assertEqual(o["pct"], 33.3)

    def test_admit_transfer_discharge(self):
        self.login("frontdesk")
        b0, b1 = self.beds[0], self.beds[1]
        r = self.client.post(f"/beds/{b0.id}/action/", {"action": "admit", "name": "Asha", "mobile": "9800000009", "doctor": self.doc.id})
        self.assertTrue(r.json()["ok"])
        b0.refresh_from_db()
        self.assertEqual(b0.status, "occupied")
        self.client.post(f"/beds/{b0.id}/action/", {"action": "transfer", "to_bed": b1.id})
        b0.refresh_from_db(); b1.refresh_from_db()
        self.assertEqual((b0.status, b1.status), ("cleaning", "occupied"))
        r = self.client.post(f"/beds/{b0.id}/action/", {"action": "admit", "name": "X", "mobile": "9800000010"})
        self.assertEqual(r.status_code, 400)  # bed being cleaned
        self.client.post(f"/beds/{b1.id}/action/", {"action": "discharge"})
        self.assertTrue(Admission.objects.get().discharged_on)


class MISTests(Base):
    def test_kpis_for_range(self):
        today = timezone.localdate()
        d1 = today - timedelta(days=2)
        p2, _ = find_or_create_patient("B", "9800000003")
        Appointment.objects.create(appt_id="A1", patient=self.patient, doctor=self.doc, department=self.dept, date=d1, time=time(10), status="completed", visit_type="new", source="online")
        Appointment.objects.create(appt_id="A2", patient=p2, doctor=self.doc, department=self.dept, date=d1, time=time(10, 15), status="completed", visit_type="followup", source="phone")
        Appointment.objects.create(appt_id="A3", patient=p2, doctor=self.doc, department=self.dept, date=d1, time=time(10, 30), status="no_show", source="online")
        Appointment.objects.create(appt_id="A4", patient=p2, doctor=self.doc, department=self.dept, date=d1, time=time(10, 45), status="cancelled", source="online")
        Collection.objects.create(date=d1, department=self.dept, payer="cash", amount=1000)
        Collection.objects.create(date=d1, department=self.dept, payer="insurance", amount=5000)
        Collection.objects.create(date=today - timedelta(days=10), department=self.dept, payer="cash", amount=999)
        k = kpis(d1, d1)
        self.assertEqual((k["opd_total"], k["opd_new"], k["opd_followup"]), (2, 1, 1))
        self.assertEqual(k["no_show_pct"], 33.3)
        self.assertEqual(k["collections_total"], 6000)
        self.assertEqual(k["collections"]["insurance"], 5000)
        self.assertEqual(k["online"], 2)

    def test_alos(self):
        ward = Ward.objects.create(name="W", ward_type="General")
        now = timezone.now()
        Admission.objects.create(patient=self.patient, ward=ward, admitted_on=now - timedelta(days=5), discharged_on=now - timedelta(days=1))
        Admission.objects.create(patient=self.patient, ward=ward, admitted_on=now - timedelta(days=3), discharged_on=now - timedelta(days=1))
        d = timezone.localdate() - timedelta(days=1)
        self.assertEqual(kpis(d, d)["alos"], 3.0)


class ImportTests(Base):
    def _csv(self, text):
        f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
        f.write(text)
        f.close()
        return f.name

    def test_mapping_validation_and_import(self):
        path = self._csv("Visit Date,Patient Name,Mobile No,Consultant,Speciality,Visit Type,Consultation Fee\n"
                         "01-12-2026,Asha,9800000011,Dr. Test One,Cardiology,New,500\n"
                         "01-12-2026,,9800000012,,Cardiology,New,500\n"
                         "31-31-2026,Bad Date,9800000013,,Cardiology,New,500\n"
                         "01-12-2026,Wrong Dept,9800000014,,Astrology,New,500\n")
        headers, rows = importer.read_rows(path)
        m = importer.guess_mapping("opd", headers)
        self.assertEqual(m["date"], "Visit Date")
        self.assertEqual(m["department"], "Speciality")
        m.update({"patient_name": "Patient Name", "mobile": "Mobile No", "doctor": "Consultant", "fee": "Consultation Fee"})
        v = importer.validate("opd", rows, m)
        self.assertEqual([bool(e) for _, _, e in v], [False, True, True, True])
        self.assertEqual(importer.do_import("opd", v), 1)
        a = Appointment.objects.get(source="import")
        self.assertEqual((a.date, a.doctor, a.fee), (date(2026, 12, 1), self.doc, 500))

    def test_collections_import(self):
        path = self._csv("Bill Date,Department,Payment Mode,Net Amount\n05-12-2026,Cardiology,TPA,\"1,200\"\n05-12-2026,Cardiology,Arogyasri,800\n")
        headers, rows = importer.read_rows(path)
        m = {"date": "Bill Date", "department": "Department", "payer": "Payment Mode", "amount": "Net Amount"}
        n = importer.do_import("collections", importer.validate("collections", rows, m))
        self.assertEqual(n, 2)
        self.assertEqual(sorted(Collection.objects.values_list("payer", "amount")), [("insurance", 1200), ("scheme", 800)])


class NABHTests(TestCase):
    def setUp(self):
        self.ch = Chapter.objects.create(code="HIC", name="Infection")
        for i, st in enumerate(["compliant", "compliant", "partial", "non_compliant"]):
            Requirement.objects.create(chapter=self.ch, code=f"HIC.{i}", summary="x", owner_department="N", owner_person="P", status=st)

    def test_readiness_per_chapter(self):
        r = chapter_readiness(self.ch)
        self.assertEqual(r["pct"], 62.5)  # (1+1+0.5+0)/4
        self.assertEqual(r["counts"]["compliant"], 2)
        self.assertEqual(overall_readiness(), 62.5)

    def test_document_review_alerts(self):
        today = timezone.localdate()
        mk = lambda n, days: ControlledDocument.objects.create(doc_no=n, title=n, doc_type="sop", department="Q", owner="O",
                                                             effective_date=today - timedelta(days=300), next_review_date=today + timedelta(days=days))
        late, soon, ok = mk("D1", -3), mk("D2", C.DOC_REVIEW_ALERT_DAYS - 1), mk("D3", C.DOC_REVIEW_ALERT_DAYS + 10)
        self.assertEqual(set(documents_due()), {late, soon})
        self.assertEqual((late.review_state, soon.review_state, ok.review_state), ("overdue", "due_soon", "ok"))

    def test_capa_overdue(self):
        today = timezone.localdate()
        a = CAPA.objects.create(title="a", corrective_action="x", owner="o", due_date=today - timedelta(days=1))
        CAPA.objects.create(title="b", corrective_action="x", owner="o", due_date=today - timedelta(days=1), status="closed")
        CAPA.objects.create(title="c", corrective_action="x", owner="o", due_date=today + timedelta(days=1))
        self.assertEqual(list(overdue_capas()), [a])
        self.assertTrue(a.is_overdue)


class AITests(Base):
    def setUp(self):
        KnowledgeDoc.objects.create(title="OPD timings", category="Timings", text="OPD is open Monday to Saturday 9 am to 8 pm.")
        KnowledgeDoc.objects.create(title="Insurance", category="Insurance", text="We accept Arogyasri and PM-JAY schemes and TPA cashless.")
        engine.build_index(force=True)
        self.s = ChatSession.objects.create(channel="whatsapp")

    @override_settings(AI_MOCK=True)
    def test_emergency_reply_in_mock_mode(self):
        r = engine.reply(self.s, "My mother is unconscious, please help")
        self.assertEqual(r["flag"], "emergency")
        self.assertIn("108", r["text"])
        self.assertIn(HospitalSettings.get().emergency_number, r["text"])
        self.assertTrue(Lead.objects.filter(source="ai").exists())  # handover

    @override_settings(AI_MOCK=True)
    def test_no_medicine_advice(self):
        r = engine.reply(self.s, "Which tablet should I take for fever?")
        self.assertEqual(r["flag"], "refusal")

    @override_settings(AI_MOCK=True)
    def test_answers_from_knowledge_base(self):
        r = engine.reply(self.s, "Do you accept Arogyasri?")
        self.assertIn("Arogyasri", r["text"])
        self.assertEqual(r["sources"], ["Insurance"])

    @override_settings(AI_MOCK=True)
    def test_ai_booking_creates_real_appointment(self):
        steps = ["book", "1", "1", "1", "1", "Kiran Kumar", "9800000077"]
        for s in steps:
            r = engine.reply(self.s, s)
        self.assertIn("Booked", r["text"])
        a = Appointment.objects.get(source="ai")
        self.assertEqual((a.doctor, a.patient.name, a.status), (self.doc, "Kiran Kumar", "booked"))

    @override_settings(AI_MOCK=True)
    def test_output_is_plain_text(self):
        KnowledgeDoc.objects.create(title="Evil", category="X", text="<script>alert(1)</script> parking information basement")
        engine.build_index(force=True)
        r = engine.reply(self.s, "parking information")
        self.assertNotIn("<script>", r["text"])


class PermissionTests(Base):
    def test_frontdesk_cannot_open_mis_or_nabh(self):
        self.login("frontdesk")
        self.assertEqual(self.client.get("/mis/").status_code, 403)
        self.assertEqual(self.client.get("/nabh/").status_code, 403)
        self.assertEqual(self.client.get("/opd/").status_code, 200)

    def test_patient_sees_only_website(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/assistant/").status_code, 200)
        for u in ["/opd/", "/beds/", "/crm/", "/mis/", "/nabh/"]:
            self.assertEqual(self.client.get(u).status_code, 302, u)  # redirect to login

    def test_quality_and_management(self):
        self.login("quality")
        self.assertEqual(self.client.get("/nabh/").status_code, 200)
        self.assertEqual(self.client.get("/mis/").status_code, 403)
        self.login("management")
        self.assertEqual(self.client.get("/mis/").status_code, 200)

    def test_reset_only_admin(self):
        self.login("frontdesk")
        self.assertEqual(self.client.post("/demo/reset/").status_code, 403)


class EscapingTests(Base):
    def test_enquiry_name_is_escaped(self):
        self.client.post("/enquiry/", {"name": "<script>x()</script>", "mobile": "9800000055", "kind": "enquiry"})
        self.login("marketing")
        r = self.client.get("/crm/")
        self.assertNotContains(r, "<script>x()</script>")
        self.assertContains(r, "&lt;script&gt;")

    def test_inr_format(self):
        self.assertEqual(inr(1234567), "₹12,34,567")
        self.assertEqual(inr(999), "₹999")
        self.assertEqual(inr_short(12500000), "₹1.25 Cr")
        self.assertEqual(inr_short(250000), "₹2.5 L")
