from django.conf import settings
from django.db import models

from config import demo_config as C


class HospitalSettings(models.Model):
    """Branding for the whole demo. One row. Edit in Admin or with `manage.py brand_demo`."""
    name = models.CharField(max_length=150, default=C.HOSPITAL_DEFAULTS["name"])
    logo = models.ImageField(upload_to="branding/", blank=True)
    tagline = models.CharField(max_length=200, default=C.HOSPITAL_DEFAULTS["tagline"])
    city = models.CharField(max_length=80, default=C.HOSPITAL_DEFAULTS["city"])
    address = models.CharField(max_length=250, default=C.HOSPITAL_DEFAULTS["address"])
    phone = models.CharField(max_length=30, default=C.HOSPITAL_DEFAULTS["phone"])
    emergency_number = models.CharField(max_length=30, default=C.HOSPITAL_DEFAULTS["emergency_number"])
    whatsapp = models.CharField(max_length=20, default=C.HOSPITAL_DEFAULTS["whatsapp"])
    email = models.EmailField(default=C.HOSPITAL_DEFAULTS["email"])
    bed_count = models.PositiveIntegerField(default=C.HOSPITAL_DEFAULTS["bed_count"])
    departments_text = models.TextField(blank=True, help_text="Shown in footer; departments themselves are edited under Departments.")
    primary_color = models.CharField(max_length=9, default=C.HOSPITAL_DEFAULTS["primary_color"])
    accent_color = models.CharField(max_length=9, default=C.HOSPITAL_DEFAULTS["accent_color"])
    nabh_status = models.CharField(max_length=150, default=C.HOSPITAL_DEFAULTS["nabh_status"])
    opd_timings = models.CharField(max_length=150, default=C.HOSPITAL_DEFAULTS["opd_timings"])
    visiting_hours = models.CharField(max_length=150, default=C.HOSPITAL_DEFAULTS["visiting_hours"])
    partner_name = models.CharField(max_length=100, blank=True)
    nabh_assessment_date = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = verbose_name_plural = "Hospital settings"

    def __str__(self):
        return self.name

    @classmethod
    def get(cls):
        obj = cls.objects.first()
        return obj or cls.objects.create()


class ModuleSwitch(models.Model):
    key = models.CharField(max_length=30, unique=True)
    label = models.CharField(max_length=80)
    enabled = models.BooleanField(default=True)

    def __str__(self):
        return self.label


class AuditLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=10)  # create / update / delete
    model = models.CharField(max_length=60)
    object_id = models.CharField(max_length=40)
    description = models.CharField(max_length=250)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return f"{self.action} {self.model} {self.object_id}"


class InterestLog(models.Model):
    feature = models.CharField(max_length=60)
    role = models.CharField(max_length=30, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]
