from datetime import date, datetime, timedelta

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils.text import slugify


class Department(models.Model):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(unique=True)
    icon = models.CharField(max_length=40, default="hospital")
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]

    def __str__(self):
        return self.name

    def save(self, *a, **kw):
        self.slug = self.slug or slugify(self.name)
        super().save(*a, **kw)


class Doctor(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="doctors")
    designation = models.CharField(max_length=100, default="Consultant")
    qualifications = models.CharField(max_length=150)
    experience_years = models.PositiveIntegerField(default=10)
    gender = models.CharField(max_length=1, choices=[("M", "Male"), ("F", "Female")])
    languages = models.CharField(max_length=120, default="English, Hindi, Telugu")
    bio = models.TextField(blank=True)
    photo = models.ImageField(upload_to="doctors/", blank=True)
    slot_minutes = models.PositiveIntegerField(default=15)
    consultation_fee = models.PositiveIntegerField(default=600)
    room = models.CharField(max_length=20, default="OPD 1")
    user = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["department__order", "name"]

    def __str__(self):
        return self.name

    def save(self, *a, **kw):
        self.slug = self.slug or slugify(self.name)
        super().save(*a, **kw)

    @property
    def initials(self):
        parts = [p for p in self.name.replace("Dr.", "").split() if p]
        return "".join(p[0] for p in parts[:2]).upper()

    @property
    def opd_days_text(self):
        names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        return ", ".join(names[d] for d in sorted({s.weekday for s in self.schedules.all()}))

    @property
    def language_list(self):
        return [x.strip() for x in self.languages.split(",") if x.strip()]


class DoctorSchedule(models.Model):
    WEEKDAYS = [(0, "Monday"), (1, "Tuesday"), (2, "Wednesday"), (3, "Thursday"), (4, "Friday"), (5, "Saturday"), (6, "Sunday")]
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name="schedules")
    weekday = models.PositiveSmallIntegerField(choices=WEEKDAYS)
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        ordering = ["weekday", "start_time"]

    def __str__(self):
        return f"{self.doctor} {self.get_weekday_display()} {self.start_time:%H:%M}-{self.end_time:%H:%M}"


class DoctorLeave(models.Model):
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name="leaves")
    date_from = models.DateField()
    date_to = models.DateField()
    reason = models.CharField(max_length=100, default="Leave")

    def __str__(self):
        return f"{self.doctor} leave {self.date_from}–{self.date_to}"


class Holiday(models.Model):
    date = models.DateField(unique=True)
    name = models.CharField(max_length=80)

    def __str__(self):
        return f"{self.name} ({self.date})"


class Patient(models.Model):
    uhid = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100)
    mobile = models.CharField(max_length=15, db_index=True)
    age = models.PositiveIntegerField(null=True, blank=True)
    gender = models.CharField(max_length=1, choices=[("M", "Male"), ("F", "Female"), ("O", "Other")], default="M")
    city = models.CharField(max_length=60, default="Hyderabad")
    birthday = models.DateField(null=True, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.uhid})"

    @classmethod
    def next_uhid(cls):
        last = cls.objects.order_by("-id").first()
        n = (last.id if last else 0) + 1
        return f"NVH{100000 + n}"


class Appointment(models.Model):
    STATUS = [("booked", "Booked"), ("arrived", "Arrived"), ("in_consultation", "In consultation"),
              ("completed", "Completed"), ("no_show", "No-show"), ("cancelled", "Cancelled")]
    SOURCE = [("online", "Website"), ("walkin", "Walk-in"), ("phone", "Phone"), ("ai", "AI assistant"), ("import", "HIS import")]
    FLOW = {"booked": ["arrived", "no_show", "cancelled"], "arrived": ["in_consultation", "cancelled"],
            "in_consultation": ["completed"], "completed": [], "no_show": ["booked"], "cancelled": []}
    appt_id = models.CharField(max_length=20, unique=True)
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="appointments")
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name="appointments")
    department = models.ForeignKey(Department, on_delete=models.PROTECT)
    date = models.DateField(db_index=True)
    time = models.TimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="booked", db_index=True)
    source = models.CharField(max_length=10, choices=SOURCE, default="online")
    visit_type = models.CharField(max_length=10, choices=[("new", "New"), ("followup", "Follow-up")], default="new")
    token_no = models.PositiveIntegerField(null=True, blank=True)
    fee = models.PositiveIntegerField(default=0)
    payer = models.CharField(max_length=10, default="cash")
    note = models.TextField(blank=True)
    follow_up_date = models.DateField(null=True, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    arrived_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["date", "time"]
        constraints = [models.UniqueConstraint(fields=["doctor", "date", "time"], condition=~Q(status="cancelled"),
                                               name="one_booking_per_slot")]

    def __str__(self):
        return f"{self.appt_id} {self.patient.name} with {self.doctor}"

    def can_move_to(self, status):
        return status in self.FLOW.get(self.status, [])


class Ward(models.Model):
    name = models.CharField(max_length=60)
    ward_type = models.CharField(max_length=30)
    floor = models.PositiveIntegerField(default=1)
    daily_rate = models.PositiveIntegerField(default=1500)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.name


class Bed(models.Model):
    STATUS = [("vacant", "Vacant"), ("occupied", "Occupied"), ("reserved", "Reserved"), ("cleaning", "Cleaning"), ("blocked", "Blocked")]
    ward = models.ForeignKey(Ward, on_delete=models.CASCADE, related_name="beds")
    number = models.CharField(max_length=10)
    status = models.CharField(max_length=10, choices=STATUS, default="vacant")

    class Meta:
        ordering = ["ward__order", "id"]

    def __str__(self):
        return f"{self.ward.name} - {self.number}"

    @property
    def current_admission(self):
        return self.admissions.filter(discharged_on__isnull=True).select_related("patient").first()


class Admission(models.Model):
    PAYER = [("cash", "Cash"), ("insurance", "Insurance / TPA"), ("scheme", "Government scheme")]
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="admissions")
    bed = models.ForeignKey(Bed, on_delete=models.SET_NULL, null=True, related_name="admissions")
    ward = models.ForeignKey(Ward, on_delete=models.SET_NULL, null=True)
    doctor = models.ForeignKey(Doctor, on_delete=models.SET_NULL, null=True)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True)
    admitted_on = models.DateTimeField(db_index=True)
    expected_discharge = models.DateField(null=True, blank=True)
    discharged_on = models.DateTimeField(null=True, blank=True, db_index=True)
    payer_type = models.CharField(max_length=10, choices=PAYER, default="cash")
    reason = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["-admitted_on"]

    def __str__(self):
        return f"{self.patient.name} in {self.bed}"

    @property
    def los_days(self):
        from django.utils import timezone
        end = self.discharged_on or timezone.now()
        return max(1, (end - self.admitted_on).days)


class HealthPackage(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    price = models.PositiveIntegerField()
    icon = models.CharField(max_length=40, default="clipboard2-heart")
    description = models.CharField(max_length=200)
    inclusions = models.TextField(help_text="One test per line")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.name

    @property
    def inclusion_list(self):
        return [x.strip() for x in self.inclusions.splitlines() if x.strip()]


class FAQ(models.Model):
    question = models.CharField(max_length=200)
    answer = models.TextField()
    category = models.CharField(max_length=40, default="General")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]
        verbose_name = "FAQ"

    def __str__(self):
        return self.question


class Review(models.Model):
    name = models.CharField(max_length=60)
    text = models.TextField()
    rating = models.PositiveSmallIntegerField(default=5)
    is_sample = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name}: {self.rating}"


class Banner(models.Model):
    title = models.CharField(max_length=120)
    text = models.CharField(max_length=250)
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.title
