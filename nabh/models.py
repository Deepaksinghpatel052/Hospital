from django.db import models
from django.utils import timezone

from config import demo_config as C


class Chapter(models.Model):
    code = models.CharField(max_length=10, unique=True)
    name = models.CharField(max_length=120)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return f"{self.code} – {self.name}"


class Requirement(models.Model):
    STATUS = [("compliant", "Compliant"), ("partial", "Partially compliant"), ("non_compliant", "Not compliant"),
              ("not_started", "Not started")]
    WEIGHT = {"compliant": 1.0, "partial": 0.5, "non_compliant": 0.0, "not_started": 0.0}
    chapter = models.ForeignKey(Chapter, on_delete=models.CASCADE, related_name="requirements")
    code = models.CharField(max_length=20)
    summary = models.CharField(max_length=300, help_text="Illustrative summary, not official NABH text")
    owner_department = models.CharField(max_length=60)
    owner_person = models.CharField(max_length=60)
    status = models.CharField(max_length=15, choices=STATUS, default="not_started")
    due_date = models.DateField(null=True, blank=True)
    comments = models.TextField(blank=True)

    class Meta:
        ordering = ["chapter__order", "code"]

    def __str__(self):
        return f"{self.code} {self.summary[:50]}"

    @property
    def is_overdue(self):
        return self.status != "compliant" and self.due_date and self.due_date < timezone.localdate()


class Evidence(models.Model):
    requirement = models.ForeignKey(Requirement, on_delete=models.CASCADE, related_name="evidence")
    file = models.FileField(upload_to="evidence/")
    note = models.CharField(max_length=150, blank=True)
    uploaded = models.DateTimeField(auto_now_add=True)


class ControlledDocument(models.Model):
    TYPES = [("policy", "Policy"), ("sop", "SOP"), ("form", "Form"), ("manual", "Manual")]
    APPROVAL = [("draft", "Draft"), ("under_review", "Under review"), ("approved", "Approved")]
    doc_no = models.CharField(max_length=30, unique=True)
    title = models.CharField(max_length=150)
    doc_type = models.CharField(max_length=10, choices=TYPES)
    department = models.CharField(max_length=60)
    owner = models.CharField(max_length=60)
    version = models.CharField(max_length=10, default="1.0")
    approval_status = models.CharField(max_length=15, choices=APPROVAL, default="approved")
    effective_date = models.DateField()
    next_review_date = models.DateField()
    is_current = models.BooleanField(default=True)
    file = models.FileField(upload_to="documents/", blank=True)

    class Meta:
        ordering = ["next_review_date"]

    def __str__(self):
        return f"{self.doc_no} {self.title}"

    @property
    def review_state(self):
        days = (self.next_review_date - timezone.localdate()).days
        if days < 0:
            return "overdue"
        if days <= C.DOC_REVIEW_ALERT_DAYS:
            return "due_soon"
        return "ok"

    @property
    def days_to_review(self):
        return (self.next_review_date - timezone.localdate()).days


class DocumentVersion(models.Model):
    document = models.ForeignKey(ControlledDocument, on_delete=models.CASCADE, related_name="versions")
    version = models.CharField(max_length=10)
    change_note = models.CharField(max_length=200)
    date = models.DateField()

    class Meta:
        ordering = ["-date"]


class InternalAudit(models.Model):
    STATUS = [("scheduled", "Scheduled"), ("in_progress", "In progress"), ("done", "Completed")]
    title = models.CharField(max_length=120)
    area = models.CharField(max_length=60)
    auditor = models.CharField(max_length=60)
    scheduled_date = models.DateField()
    status = models.CharField(max_length=12, choices=STATUS, default="scheduled")
    checklist = models.TextField(blank=True, help_text="One item per line")

    class Meta:
        ordering = ["-scheduled_date"]

    def __str__(self):
        return self.title


class AuditFinding(models.Model):
    SEVERITY = [("low", "Low"), ("medium", "Medium"), ("high", "High")]
    audit = models.ForeignKey(InternalAudit, on_delete=models.CASCADE, related_name="findings")
    text = models.CharField(max_length=250)
    severity = models.CharField(max_length=8, choices=SEVERITY, default="medium")

    def __str__(self):
        return self.text[:60]


class Incident(models.Model):
    TYPES = [("fall", "Patient fall"), ("medication", "Medication error"), ("needle", "Needle-stick injury"),
             ("equipment", "Equipment failure"), ("fire", "Fire / safety"), ("behaviour", "Violence / behaviour"),
             ("other", "Other")]
    SEVERITY = [("low", "Low"), ("medium", "Medium"), ("high", "High"), ("critical", "Critical")]
    STATUS = [("open", "Open"), ("in_progress", "Under investigation"), ("closed", "Closed")]
    incident_type = models.CharField(max_length=12, choices=TYPES)
    location = models.CharField(max_length=60)
    severity = models.CharField(max_length=10, choices=SEVERITY)
    description = models.TextField()
    reported_on = models.DateTimeField(default=timezone.now)
    investigation = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=STATUS, default="open")

    class Meta:
        ordering = ["-reported_on"]

    def __str__(self):
        return f"{self.get_incident_type_display()} at {self.location}"


class CAPA(models.Model):
    STATUS = [("open", "Open"), ("in_progress", "In progress"), ("closed", "Closed")]
    title = models.CharField(max_length=150)
    finding = models.ForeignKey(AuditFinding, null=True, blank=True, on_delete=models.SET_NULL, related_name="capas")
    incident = models.ForeignKey(Incident, null=True, blank=True, on_delete=models.SET_NULL, related_name="capas")
    corrective_action = models.TextField()
    preventive_action = models.TextField(blank=True)
    owner = models.CharField(max_length=60)
    due_date = models.DateField()
    status = models.CharField(max_length=12, choices=STATUS, default="open")
    closure_evidence = models.FileField(upload_to="capa/", blank=True)
    closed_on = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["due_date"]
        verbose_name = "CAPA"
        verbose_name_plural = "CAPAs"

    def __str__(self):
        return self.title

    @property
    def is_overdue(self):
        return self.status != "closed" and self.due_date < timezone.localdate()


class Indicator(models.Model):
    name = models.CharField(max_length=100)
    unit = models.CharField(max_length=10)
    target = models.FloatField()
    higher_is_better = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.name

    def on_target(self, value):
        return value >= self.target if self.higher_is_better else value <= self.target


class IndicatorValue(models.Model):
    indicator = models.ForeignKey(Indicator, on_delete=models.CASCADE, related_name="values")
    month = models.DateField(help_text="First day of the month")
    value = models.FloatField()

    class Meta:
        ordering = ["month"]
        unique_together = [("indicator", "month")]
