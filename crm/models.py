from django.conf import settings
from django.db import models


class Lead(models.Model):
    SOURCES = [("website", "Website form"), ("ai", "AI assistant"), ("callback", "Call-back request"), ("phone", "Phone"),
               ("walkin", "Walk-in"), ("camp", "Health camp"), ("doctor_ref", "Doctor referral"), ("corporate", "Corporate referral")]
    STAGES = [("new", "New"), ("contacted", "Contacted"), ("booked_appt", "Appointment booked"), ("visited", "Visited"),
              ("converted", "Admitted / Package taken"), ("lost", "Lost")]
    ENQUIRY = [("consultation", "Consultation"), ("package", "Health package"), ("surgery", "Surgery"), ("other", "Other")]
    name = models.CharField(max_length=100)
    mobile = models.CharField(max_length=15)
    source = models.CharField(max_length=12, choices=SOURCES, default="website")
    camp_name = models.CharField(max_length=80, blank=True)
    referrer = models.CharField(max_length=80, blank=True)
    enquiry_type = models.CharField(max_length=15, choices=ENQUIRY, default="consultation")
    department = models.ForeignKey("hospital.Department", null=True, blank=True, on_delete=models.SET_NULL)
    doctor = models.ForeignKey("hospital.Doctor", null=True, blank=True, on_delete=models.SET_NULL)
    package = models.ForeignKey("hospital.HealthPackage", null=True, blank=True, on_delete=models.SET_NULL)
    details = models.TextField(blank=True)
    stage = models.CharField(max_length=12, choices=STAGES, default="new", db_index=True)
    follow_up_date = models.DateField(null=True, blank=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    chat_transcript = models.TextField(blank=True)
    created = models.DateTimeField(db_index=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return f"{self.name} ({self.get_source_display()})"

    @property
    def interest(self):
        return self.package or self.doctor or self.department or self.get_enquiry_type_display()


class CallLog(models.Model):
    OUTCOMES = [("reached", "Reached"), ("no_answer", "No answer"), ("busy", "Busy"), ("call_back", "Asked to call back"),
                ("booked", "Booked appointment"), ("not_interested", "Not interested"), ("whatsapp", "WhatsApp sent")]
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="calls")
    outcome = models.CharField(max_length=15, choices=OUTCOMES)
    note = models.CharField(max_length=250, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]


class MessageTemplate(models.Model):
    """Message template + automation on/off switch. Placeholders in {curly} braces."""
    key = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=200, blank=True)
    body = models.TextField()
    enabled = models.BooleanField(default=True)
    is_automation = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.name

    def render(self, **ctx):
        class Safe(dict):
            def __missing__(self, k):
                return "{" + k + "}"
        return self.body.format_map(Safe(**ctx))


class AutomationLog(models.Model):
    template_key = models.CharField(max_length=40)
    template_name = models.CharField(max_length=80)
    recipient = models.CharField(max_length=100)
    mobile = models.CharField(max_length=15)
    message = models.TextField()
    trigger = models.CharField(max_length=60, default="manual")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]
