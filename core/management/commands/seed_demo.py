"""Creates the complete fictional demo: python manage.py seed_demo  (wipes and re-creates all data)."""
import csv
import random
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.core.management import BaseCommand, call_command
from django.db import transaction
from django.utils import timezone

from assistant.models import KnowledgeDoc
from config import demo_config as C
from core import seed_data as S
from core.models import HospitalSettings, ModuleSwitch
from crm.models import AutomationLog, CallLog, Lead, MessageTemplate
from hospital.models import (FAQ, Admission, Appointment, Banner, Bed, Department, Doctor, DoctorLeave, DoctorSchedule,
                             HealthPackage, Holiday, Patient, Review, Ward)
from mis.models import Collection, TPAClaim
from nabh.models import (CAPA, AuditFinding, Chapter, ControlledDocument, DocumentVersion, Incident, Indicator,
                         IndicatorValue, InternalAudit, Requirement)

R = random.Random(42)


def aware(d, t):
    return timezone.make_aware(datetime.combine(d, t))


def fake_mobile():
    return f"98{R.randint(0, 99999999):08d}"


def fake_name():
    return f"{R.choice(S.FIRST)} {R.choice(S.LAST)}"


class Command(BaseCommand):
    help = "Wipe the database and load the fictional demo hospital."

    def handle(self, *args, **opts):
        R.seed(42)
        call_command("flush", interactive=False, verbosity=0)
        with transaction.atomic():
            self.today = timezone.localdate()
            self.now = timezone.localtime()
            self.users()
            self.settings()
            self.doctors()
            self.content()
            self.patients()
            self.appointments()
            self.beds_and_admissions()
            self.collections()
            self.crm()
            self.templates()
            self.nabh()
            self.knowledge()
        self.sample_files()
        if opts.get("verbosity", 1):
            self.stdout.write(self.style.SUCCESS(
                f"Demo ready: {Appointment.objects.count()} appointments, {Admission.objects.count()} admissions, "
                f"{Bed.objects.filter(status='occupied').count()}/{Bed.objects.count()} beds occupied, "
                f"{Lead.objects.count()} leads."))

    # ------------------------------------------------------------------
    def users(self):
        for key, label, username, *_ in C.ROLES:
            if not username:
                continue
            g, _ = Group.objects.get_or_create(name=key)
            u = User.objects.create_user(username, f"{username}@demo.example", C.DEMO_PASSWORD, first_name=label,
                                         is_staff=(key == "admin"), is_superuser=(key == "admin"))
            if key != "admin":
                u.groups.add(g)

    def settings(self):
        HospitalSettings.objects.create(nabh_assessment_date=self.today + timedelta(days=75),
                                        departments_text=", ".join(d for d, _ in C.DEPARTMENTS),
                                        partner_name=settings.PARTNER_NAME)
        for key, label, *_ in C.MODULES:
            ModuleSwitch.objects.create(key=key, label=label)

    def doctors(self):
        self.depts = {}
        for i, (name, icon) in enumerate(C.DEPARTMENTS):
            self.depts[name] = Department.objects.create(name=name, icon=icon, order=i, description=S.DEPT_TEXT[name])
        self.docs = []
        for i, (name, dept, g, q, des, exp, lang, fee, sched) in enumerate(S.DOCTORS):
            d = Doctor.objects.create(
                name=name, department=self.depts[dept], gender=g, qualifications=q, designation=des,
                experience_years=exp, languages=lang, consultation_fee=fee, room=f"OPD {i + 1}",
                slot_minutes=20 if dept in ("Cardiology", "Nephrology") else 15,
                bio=f"{name} is a {des.lower()} with {exp} years of experience in {dept.lower()}. "
                    f"Speaks {lang}. (Fictional profile for the demo.)")
            for wd, (s, e) in S.SCHEDULES[sched].items():
                DoctorSchedule.objects.create(doctor=d, weekday=wd, start_time=time.fromisoformat(s),
                                              end_time=time.fromisoformat(e))
            self.docs.append(d)
        self.docs[0].user = User.objects.get(username="doctor")
        self.docs[0].save()
        nxt = self.today + timedelta(days=(7 - self.today.weekday()) % 7 or 7)
        DoctorLeave.objects.create(doctor=self.docs[4], date_from=nxt, date_to=nxt + timedelta(days=2), reason="Conference")
        Holiday.objects.create(date=self.today + timedelta(days=20), name="Hospital holiday (sample)")

    def content(self):
        for i, (n, p, ic, desc, inc) in enumerate(S.PACKAGES):
            HealthPackage.objects.create(name=n, slug=n.lower().replace(" ", "-").replace("'", ""), price=p, icon=ic,
                                         description=desc, inclusions=inc, order=i)
        for i, (q, a, c) in enumerate(S.FAQS):
            FAQ.objects.create(question=q, answer=a, category=c, order=i)
        for n, t, r in S.REVIEWS:
            Review.objects.create(name=n, text=t, rating=r)
        Banner.objects.create(title="Free BP and sugar check every Sunday",
                              text="Walk in between 8 am and 11 am at the OPD lobby.")

    def patients(self):
        objs = []
        for i in range(3500):
            bd = date(R.randint(1950, 2018), R.randint(1, 12), R.randint(1, 28))
            objs.append(Patient(uhid=f"NVH{100001 + i}", name=fake_name(), mobile=fake_mobile(),
                                age=max(1, self.today.year - bd.year), gender=R.choice("MF"),
                                birthday=bd if R.random() < 0.6 else None))
        Patient.objects.bulk_create(objs, batch_size=1000)
        self.patient_ids = list(Patient.objects.values_list("id", flat=True))
        Patient.objects.filter(id__in=self.patient_ids[:4]).update(birthday=self.today.replace(year=1980))

    # ------------------------------------------------------------------
    def appointments(self):
        from hospital.services import all_slots
        objs, n = [], 0
        dept_load = {"General Medicine": 0.85, "Cardiology": 0.7, "Orthopaedics": 0.75, "Obstetrics & Gynaecology": 0.8,
                     "Paediatrics": 0.8, "General Surgery": 0.55, "ENT": 0.6, "Dermatology": 0.65, "Nephrology": 0.5,
                     "Emergency & Critical Care": 0.35}
        now_dt = self.now.replace(tzinfo=None)
        tokens = defaultdict(int)
        for offset in range(-90, 8):
            day = self.today + timedelta(days=offset)
            season = 1 + 0.12 * ((offset % 30) / 30)
            wk = {0: 1.15, 1: 1.0, 2: 0.95, 3: 1.0, 4: 0.95, 5: 1.05, 6: 0.7}[day.weekday()]
            for d in self.docs:
                for t in all_slots(d, day):
                    fill = dept_load[d.department.name] * wk * season * (0.5 if offset > 0 else 1) * R.uniform(0.85, 1.1)
                    if R.random() > fill:
                        continue
                    n += 1
                    src = R.choices(["online", "ai", "phone", "walkin"], [30, 12, 23, 35])[0]
                    slot_dt = datetime.combine(day, t)
                    if offset < 0:
                        noshow = 0.17 if d.name == "Dr. Rohit Kulkarni" else 0.07
                        st = R.choices(["completed", "no_show", "cancelled"], [1 - noshow - 0.03, noshow, 0.03])[0]
                        if src == "walkin" and st == "no_show":
                            st = "completed"
                    elif offset == 0:
                        if slot_dt < now_dt - timedelta(minutes=45):
                            st = R.choices(["completed", "no_show"], [0.93, 0.07])[0]
                        elif slot_dt < now_dt:
                            st = R.choice(["arrived", "arrived", "completed"])
                        else:
                            st = R.choices(["booked", "arrived"], [0.85, 0.15])[0] if slot_dt < now_dt + timedelta(minutes=40) else "booked"
                        if src == "walkin" and st == "no_show":
                            st = "completed"
                    else:
                        st = "booked"
                    if offset >= 0 and src == "walkin" and st == "booked":
                        src = "phone"
                    a = Appointment(appt_id=f"AP{n:06d}", patient_id=R.choice(self.patient_ids), doctor=d,
                                    department=d.department, date=day, time=t, status=st, source=src,
                                    visit_type=R.choices(["new", "followup"], [55, 45])[0], fee=d.consultation_fee,
                                    payer=R.choices(["cash", "insurance"], [85, 15])[0])
                    if offset == 0 and st in ("arrived", "completed"):
                        tokens[d.id] += 1
                        a.token_no = tokens[d.id]
                        a.arrived_at = aware(day, t)
                    if offset > -3 and st == "completed" and R.random() < 0.3:
                        a.follow_up_date = day + timedelta(days=R.choice([7, 10, 14]))
                    objs.append(a)
        Appointment.objects.bulk_create(objs, batch_size=2000)
        for d in self.docs:
            a = Appointment.objects.filter(doctor=d, date=self.today, status="arrived").order_by("token_no").first()
            if a:
                a.status = "in_consultation"
                a.save(update_fields=["status"])

    # ------------------------------------------------------------------
    def beds_and_admissions(self):
        targets = {"General Ward A": 0.8, "General Ward B": 0.75, "Semi-private": 0.72, "Private": 0.62, "ICU": 0.93, "NICU": 0.7}
        los = {"General": (2, 6), "Semi-private": (2, 6), "Private": (2, 5), "ICU": (3, 9), "NICU": (4, 12)}
        reasons = ["Fever with dehydration", "Planned surgery", "Delivery", "Fracture", "Chest pain evaluation", "Dengue",
                   "Pneumonia", "Dialysis", "Observation", "Diabetes control", "Appendicitis", "Newborn care"]
        ward_dept = {"ICU": ["Emergency & Critical Care", "Cardiology", "Nephrology"], "NICU": ["Paediatrics"]}
        general_depts = [x for x in self.depts if x != "Emergency & Critical Care"]
        adms = []

        def pick(wtype):
            dept = self.depts[R.choice(ward_dept.get(wtype) or general_depts)]
            return dept, R.choice([d for d in self.docs if d.department_id == dept.id])

        for i, (name, wtype, floor, nbeds, rate) in enumerate(C.WARDS):
            w = Ward.objects.create(name=name, ward_type=wtype, floor=floor, daily_rate=rate, order=i)
            prefix = "".join(x[0] for x in name.replace("-", " ").split())[:2].upper()
            Bed.objects.bulk_create([Bed(ward=w, number=f"{prefix}-{j + 1:02d}") for j in range(nbeds)])
            beds = list(w.beds.all())
            free_from = {b.id: self.today - timedelta(days=100) for b in beds}
            lo, hi = los[wtype]
            per_day = nbeds * targets[name] / ((lo + hi) / 2)
            current = {}
            for offset in range(-95, 1):
                day = self.today + timedelta(days=offset)
                for _ in range(int(per_day * R.uniform(0.75, 1.25) + R.random())):
                    free = [b for b in beds if free_from[b.id] <= day and b.id not in current]
                    if not free:
                        break
                    b = R.choice(free)
                    dis = day + timedelta(days=R.randint(lo, hi))
                    dept, doc = pick(wtype)
                    a = Admission(patient_id=R.choice(self.patient_ids), bed=b, ward=w, doctor=doc, department=dept,
                                  admitted_on=aware(day, time(R.randint(8, 20), R.choice([0, 15, 30, 45]))),
                                  expected_discharge=dis, payer_type=R.choices(["cash", "insurance", "scheme"], [45, 38, 17])[0],
                                  reason=R.choice(reasons))
                    if dis < self.today:
                        a.discharged_on = aware(dis, time(R.randint(10, 17), R.choice([0, 30])))
                    else:
                        current[b.id] = a
                    free_from[b.id] = dis
                    adms.append(a)
            target = round(nbeds * targets[name])
            cur = list(current.items())
            R.shuffle(cur)
            while len(cur) > target:
                _, a = cur.pop()
                a.discharged_on = max(aware(self.today - timedelta(days=1), time(12)), a.admitted_on + timedelta(hours=6))
            occupied = {bid for bid, _ in cur}
            for b in beds:
                if len(occupied) >= target:
                    break
                if b.id not in occupied:
                    dept, doc = pick(wtype)
                    adms.append(Admission(patient_id=R.choice(self.patient_ids), bed=b, ward=w, doctor=doc, department=dept,
                                          admitted_on=aware(self.today - timedelta(days=R.randint(1, 3)), time(R.randint(8, 11))),
                                          expected_discharge=self.today + timedelta(days=R.randint(1, 4)),
                                          payer_type=R.choice(["cash", "insurance", "scheme"]), reason=R.choice(reasons)))
                    occupied.add(b.id)
            Bed.objects.filter(id__in=occupied).update(status="occupied")
            vac = [b.id for b in beds if b.id not in occupied]
            R.shuffle(vac)
            if wtype == "General" and len(vac) > 4:
                Bed.objects.filter(id__in=vac[:2]).update(status="cleaning")
                Bed.objects.filter(id__in=vac[2:3]).update(status="reserved")
                Bed.objects.filter(id__in=vac[3:4]).update(status="blocked")
        Admission.objects.bulk_create(adms, batch_size=1000)
        for a in Admission.objects.filter(discharged_on__isnull=True).order_by("?")[:8]:
            a.expected_discharge = self.today
            a.save(update_fields=["expected_discharge"])

    def collections(self):
        agg = defaultdict(int)
        for d, dept, fee, payer in Appointment.objects.filter(status__in=["completed", "arrived", "in_consultation"]).values_list(
                "date", "department_id", "fee", "payer"):
            agg[(d, dept, "cash" if payer == "cash" else "insurance", "opd")] += fee
        for a in Admission.objects.filter(discharged_on__isnull=False).select_related("ward"):
            d = timezone.localtime(a.discharged_on).date()
            agg[(d, a.department_id, a.payer_type, "ipd")] += int(a.los_days * a.ward.daily_rate * R.uniform(2.2, 3.5))
        prices = [p.price for p in HealthPackage.objects.all()]
        gm = self.depts["General Medicine"].id
        for off in range(-90, 1):
            d = self.today + timedelta(days=off)
            for _ in range(R.randint(1, 6)):
                agg[(d, gm, "cash", "package")] += R.choice(prices)
            for dept in self.depts.values():
                if R.random() < 0.5:
                    agg[(d, dept.id, R.choices(["cash", "insurance", "scheme"], [60, 30, 10])[0], "ipd")] += R.randint(8, 40) * 1000
        Collection.objects.bulk_create([Collection(date=d, department_id=dp, payer=p, service=s, amount=v)
                                        for (d, dp, p, s), v in agg.items()], batch_size=2000)
        claims = []
        for i in range(45):
            sub = self.today - timedelta(days=R.randint(1, 110))
            age = (self.today - sub).days
            st = "settled" if age > 30 and R.random() < 0.55 else R.choice(["pending", "pending", "query"])
            claims.append(TPAClaim(claim_no=f"CLM{24000 + i}", patient_name=fake_name(), insurer=R.choice(C.INSURANCE_PARTNERS),
                                   amount=R.randint(35, 320) * 1000, submitted_on=sub, status=st,
                                   settled_on=sub + timedelta(days=R.randint(15, 40)) if st == "settled" else None))
        TPAClaim.objects.bulk_create(claims)

    # ------------------------------------------------------------------
    def crm(self):
        packages = list(HealthPackage.objects.all())
        mk = User.objects.get(username="marketing")
        stages_w = [("new", 14), ("contacted", 18), ("booked_appt", 16), ("visited", 18), ("converted", 20), ("lost", 14)]
        src_w = [("website", 18), ("ai", 14), ("callback", 10), ("phone", 16), ("walkin", 8), ("camp", 16),
                 ("doctor_ref", 10), ("corporate", 8)]
        details = ["Knee pain for 3 months, wants to see an ortho doctor", "Asked about cost of full body check",
                   "Wants second opinion for gallbladder surgery", "Pregnancy - looking for a gynaecologist",
                   "Asked about cashless insurance for surgery", "Child vaccination enquiry", "Skin allergy, wants appointment",
                   "Father on dialysis elsewhere, asking about our unit", "Corporate annual health check for 40 staff"]
        for i in range(60):
            src = R.choices([s for s, _ in src_w], [w for _, w in src_w])[0]
            stage = R.choices([s for s, _ in stages_w], [w for _, w in stages_w])[0]
            created = self.now - timedelta(days=R.randint(0, 60), hours=R.randint(0, 10))
            kind = R.choices(["consultation", "package", "surgery"], [55, 30, 15])[0]
            dept = R.choice(list(self.depts.values()))
            fu = None if stage in ("converted", "lost") else self.today + timedelta(days=R.choice([-4, -2, -1, 0, 0, 0, 1, 2, 3, 5]))
            lead = Lead.objects.create(
                name=fake_name(), mobile=fake_mobile(), source=src, enquiry_type=kind,
                department=dept if kind != "package" else None,
                doctor=R.choice([d for d in self.docs if d.department_id == dept.id]) if kind == "surgery" else None,
                package=R.choice(packages) if kind == "package" else None,
                camp_name=R.choice(S.CAMPS) if src == "camp" else "",
                referrer=("Dr. " + R.choice(S.LAST) + " Clinic") if src == "doctor_ref" else ("Sample Tech Pvt Ltd" if src == "corporate" else ""),
                details=R.choice(details), stage=stage, follow_up_date=fu, owner=mk, created=created)
            for _ in range(0 if stage == "new" else R.randint(1, 3)):
                CallLog.objects.create(lead=lead, outcome=R.choice(["reached", "no_answer", "call_back", "whatsapp"]),
                                       note="Spoke about timings and fees." if R.random() < 0.5 else "", user=mk)

    def templates(self):
        for i, (key, name, desc, body, auto) in enumerate(S.TEMPLATES):
            MessageTemplate.objects.create(key=key, name=name, description=desc, body=body, is_automation=auto, order=i)
        hs = HospitalSettings.get()
        t = MessageTemplate.objects.get(key="reminder")
        for a in Appointment.objects.filter(date=self.today + timedelta(days=1)).select_related("patient", "doctor")[:6]:
            AutomationLog.objects.create(template_key="reminder", template_name=t.name, recipient=a.patient.name,
                                         mobile=a.patient.mobile, trigger="Scheduled 6:00 pm",
                                         message=t.render(name=a.patient.name, date=a.date.strftime("%d-%m-%Y"),
                                                          time=a.time.strftime("%I:%M %p"), doctor=a.doctor.name, hospital=hs.name))

    # ------------------------------------------------------------------
    def nabh(self):
        people = {"AAC": ("Front office", "Ms. Rekha (Front office manager)"), "COP": ("Medical", "Dr. Arjun Rao"),
                  "MOM": ("Pharmacy", "Mr. Satish (Chief pharmacist)"), "PRE": ("Administration", "Ms. Fatima (Patient relations)"),
                  "HIC": ("Nursing", "Sr. Mary (Infection control nurse)"), "PSQ": ("Quality", "Ms. Divya (Quality manager)"),
                  "ROM": ("Management", "Mr. Prasad (Administrator)"), "FMS": ("Maintenance", "Mr. Ravi (Facility head)"),
                  "HRM": ("HR", "Ms. Anjali (HR manager)"), "IMS": ("MRD", "Mr. Kishore (MRD in-charge)")}
        weights = {"AAC": [55, 25, 10, 10], "COP": [45, 30, 10, 15], "MOM": [40, 30, 15, 15], "PRE": [65, 20, 5, 10],
                   "HIC": [60, 25, 10, 5], "PSQ": [35, 30, 15, 20], "ROM": [70, 20, 5, 5], "FMS": [40, 30, 20, 10],
                   "HRM": [50, 25, 10, 15], "IMS": [35, 25, 20, 20]}
        for i, (code, name) in enumerate(C.NABH_CHAPTERS):
            ch = Chapter.objects.create(code=code, name=name, order=i)
            dept, person = people[code]
            for j, summ in enumerate(S.NABH_REQ[code]):
                for k in range(2):
                    st = R.choices(["compliant", "partial", "non_compliant", "not_started"], weights[code])[0]
                    Requirement.objects.create(
                        chapter=ch, code=f"{code}.{j + 1}.{chr(97 + k)}",
                        summary=summ if k == 0 else f"Records and evidence kept for: {summ[0].lower() + summ[1:]}",
                        owner_department=dept, owner_person=person, status=st,
                        due_date=self.today + timedelta(days=R.randint(-20, 60)),
                        comments="Evidence filed in the quality office." if st == "compliant" else "")
        for i, (title, typ, dept) in enumerate(S.DOCS):
            if i < 5:
                nr = self.today - timedelta(days=R.randint(3, 40))
            elif i < 12:
                nr = self.today + timedelta(days=R.randint(1, 29))
            else:
                nr = self.today + timedelta(days=R.randint(35, 330))
            eff = nr - timedelta(days=365)
            d = ControlledDocument.objects.create(
                doc_no=f"NVH/{dept[:3].upper()}/{typ.upper()}/{i + 1:03d}", title=title, doc_type=typ, department=dept,
                owner=f"{dept} head", version=f"{R.randint(1, 3)}.{R.randint(0, 2)}",
                approval_status="under_review" if i in (2, 7) else "approved", effective_date=eff, next_review_date=nr)
            DocumentVersion.objects.create(document=d, version="1.0", change_note="First issue", date=eff - timedelta(days=730))
            DocumentVersion.objects.create(document=d, version=d.version, change_note="Annual review, updated contacts", date=eff)
        audits = [("Hand hygiene audit - wards", "Wards", "Sr. Mary", -25, "done"),
                  ("Medication storage audit", "Pharmacy", "Ms. Divya", -18, "done"),
                  ("Fire safety audit", "Whole hospital", "Mr. Ravi", -10, "done"),
                  ("Medical records audit", "MRD", "Ms. Divya", -4, "in_progress"),
                  ("ICU care bundle audit", "ICU", "Dr. Harini Krishnan", 6, "scheduled"),
                  ("Biomedical waste audit", "All areas", "Sr. Mary", 14, "scheduled")]
        findings = [("Hand rub dispenser empty in General Ward B", "medium"), ("Hand hygiene compliance 72% in ICU night shift", "high"),
                    ("Look-alike medicines stored side by side", "high"), ("Expired injection found in crash cart", "high"),
                    ("Fire extinguisher refill overdue in Block B", "medium"), ("Exit sign not lit on floor 3", "low"),
                    ("Consent form not signed by witness in 3 files", "medium")]
        fi, found = 0, []
        for t, area, aud, off, st in audits:
            a = InternalAudit.objects.create(title=t, area=area, auditor=aud, scheduled_date=self.today + timedelta(days=off), status=st,
                                             checklist="Policy available at point of use\nStaff aware of the process\nRecords complete\nSupplies available")
            if st != "scheduled":
                for _ in range(2 if fi < 6 else 1):
                    if fi < len(findings):
                        found.append(AuditFinding.objects.create(audit=a, text=findings[fi][0], severity=findings[fi][1]))
                        fi += 1
        owners = ["Sr. Mary", "Mr. Satish", "Mr. Ravi", "Ms. Divya", "Ms. Rekha"]
        for i, f in enumerate(found[:-1]):  # last finding left without CAPA, to show in the tour
            st = ["closed", "closed", "in_progress", "open", "in_progress", "open", "open"][i % 7]
            CAPA.objects.create(title=f"Fix: {f.text}", finding=f, corrective_action="Correct the issue found and check again in one week.",
                                preventive_action="Add to the daily checklist and train staff.", owner=R.choice(owners),
                                due_date=self.today + timedelta(days=[-15, -10, -5, -3, 7, 12, 20][i % 7]), status=st,
                                closed_on=self.today - timedelta(days=5) if st == "closed" else None)
        inc = [("fall", "General Ward A", "medium", "Elderly patient slipped near the washroom at night."),
               ("medication", "Private ward", "low", "Dose given 1 hour late due to shift change."),
               ("needle", "Laboratory", "medium", "Needle-stick injury to a phlebotomist."),
               ("equipment", "ICU", "high", "Ventilator alarm failed during routine check."),
               ("behaviour", "Emergency", "medium", "Attendant shouted at a nurse during a busy shift."),
               ("fall", "Paediatric OPD", "low", "Child fell from the examination couch, no injury."),
               ("fire", "Kitchen", "low", "Small fire from a short circuit, put out immediately."),
               ("medication", "General Ward B", "high", "Wrong strength of insulin dispensed, caught before giving.")]
        for i, (t, loc, sev, desc) in enumerate(inc):
            x = Incident.objects.create(incident_type=t, location=loc, severity=sev, description=desc,
                                        reported_on=self.now - timedelta(days=R.randint(1, 60)),
                                        status=["closed", "in_progress", "open"][i % 3],
                                        investigation="Root cause discussed in the quality meeting." if i % 3 != 2 else "")
            if sev == "high":
                CAPA.objects.create(title=f"Prevent repeat: {x.get_incident_type_display()} in {loc}", incident=x,
                                    corrective_action="Immediate review of the case and staff briefing.",
                                    preventive_action="Update SOP and add a double-check step.", owner=R.choice(owners),
                                    due_date=self.today + timedelta(days=R.choice([-7, 10])), status="open")
        base = {"Hand-hygiene compliance": (78, 1.0), "Patient falls per 1000 patient days": (1.1, -0.05),
                "Medication errors per 1000 prescriptions": (2.0, -0.08), "Re-admissions within 30 days": (5.0, -0.15),
                "Patient feedback score": (4.0, 0.04), "Surgical site infection rate": (2.4, -0.07)}
        for i, (name, unit, target, hib) in enumerate(C.QUALITY_INDICATORS):
            ind = Indicator.objects.create(name=name, unit=unit, target=target, higher_is_better=hib, order=i)
            b, step = base[name]
            months, m = [], self.today.replace(day=1)
            for _ in range(12):
                months.insert(0, m)
                m = (m - timedelta(days=1)).replace(day=1)
            for k, mm in enumerate(months):
                v = b + step * k + R.uniform(-abs(step) * 2, abs(step) * 2)
                cap = 100 if unit == "%" else 5 if unit == "/5" else v
                IndicatorValue.objects.create(indicator=ind, month=mm, value=round(max(0, min(v, cap)), 2))

    def knowledge(self):
        hs = HospitalSettings.get()
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        for dept in Department.objects.all():
            lines = [f"{dept.name} department at {hs.name}: {dept.description}"]
            for d in dept.doctors.all():
                sch = ", ".join(f"{days[s.weekday][:3]} {s.start_time:%I:%M %p}-{s.end_time:%I:%M %p}" for s in d.schedules.all())
                lines.append(f"{d.name} ({dept.name}, {d.qualifications}) sits in OPD on {sch}. Consultation fee Rs {d.consultation_fee}.")
            KnowledgeDoc.objects.create(title=f"{dept.name} doctors", category="Doctors", text=" ".join(lines))
        for p in HealthPackage.objects.all():
            KnowledgeDoc.objects.create(title=f"{p.name} health package", category="Packages",
                                        text=f"{p.name} health package costs Rs {p.price}. {p.description} Tests included: "
                                             + ", ".join(p.inclusion_list) + ". Come fasting for 10-12 hours. Reports in 24 hours.")
        for f in FAQ.objects.all():
            KnowledgeDoc.objects.create(title=f.question, category=f.category, text=f.answer)
        KnowledgeDoc.objects.create(title="Insurance and TPA partners", category="Insurance",
                                    text="Insurance, TPA and government schemes accepted for cashless treatment: "
                                         + ", ".join(C.INSURANCE_PARTNERS)
                                         + ". Bring the insurance card, photo ID and policy copy. Pre-authorisation is done by our TPA desk.")
        KnowledgeDoc.objects.create(title="Contact, address and emergency", category="Contact",
                                    text=f"{hs.name}, {hs.address}. Phone {hs.phone}. 24x7 Emergency {hs.emergency_number}. "
                                         f"WhatsApp {hs.whatsapp}. Email {hs.email}. Ambulance: call 108 or our emergency number.")
        KnowledgeDoc.objects.create(title="Facilities", category="Facilities",
                                    text=f"{hs.bed_count} beds, ICU, NICU, modular operation theatres, dialysis unit, 24x7 lab and "
                                         "pharmacy, CT scan, digital X-ray, ultrasound, cafeteria, parking and wheelchair access.")

    def sample_files(self):
        from openpyxl import Workbook
        out = settings.BASE_DIR / "sample_data"
        out.mkdir(exist_ok=True)
        y, t = self.today - timedelta(days=1), self.today
        with open(out / "opd_register_from_HIS.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Visit Date", "Patient Name", "Mobile No", "Consultant", "Speciality", "Visit Type", "Consultation Fee"])
            for i in range(40):
                d = self.docs[i % len(self.docs)]
                w.writerow([(y if i % 2 else t).strftime("%d-%m-%Y"), fake_name(), fake_mobile(), d.name,
                            d.department.name, R.choice(["New", "Follow-up"]), d.consultation_fee])
            w.writerow([t.strftime("%d-%m-%Y"), "", "9800000000", "Dr. Unknown", "Cardiology", "New", 500])
            w.writerow(["31-31-2024", "Test Patient", "9800000000", "", "Cardiology", "New", 500])
        wb = Workbook()
        ws = wb.active
        ws.append(["IP Admission Date", "IP Discharge Date", "Patient", "Department", "Ward", "Payer Type"])
        for i in range(15):
            ad = self.today - timedelta(days=R.randint(2, 8))
            ws.append([ad.strftime("%d-%m-%Y"), (ad + timedelta(days=R.randint(1, 4))).strftime("%d-%m-%Y"),
                       fake_name(), R.choice(list(self.depts)), R.choice(["General", "Private", "ICU"]),
                       R.choice(["Cash", "TPA", "PM-JAY"])])
        wb.save(out / "ipd_register_from_HIS.xlsx")
        with open(out / "collections_from_HIS.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Bill Date", "Department", "Payment Mode", "Net Amount", "Service Type"])
            for i in range(30):
                w.writerow([t.strftime("%d-%m-%Y"), R.choice(list(self.depts)), R.choice(["Cash", "UPI", "TPA", "Arogyasri"]),
                            R.randint(5, 120) * 100, R.choice(["OPD", "IPD", "Package"])])
        wb = Workbook()
        ws = wb.active
        ws.append(["Chapter code", "Code", "Requirement", "Owner department", "Owner", "Due date (dd-mm-yyyy)"])
        ws.append(["HIC", "HIC.9.a", "Example: isolation room checklist available", "Nursing", "Sr. Mary",
                   (self.today + timedelta(days=30)).strftime("%d-%m-%Y")])
        ws.append(["FMS", "FMS.9.a", "Example: lift safety certificate valid", "Maintenance", "Mr. Ravi",
                   (self.today + timedelta(days=45)).strftime("%d-%m-%Y")])
        wb.save(out / "nabh_checklist_template.xlsx")
