from django.db import models


class Collection(models.Model):
    PAYERS = [("cash", "Cash / UPI / Card"), ("insurance", "Insurance / TPA"), ("scheme", "Government scheme")]
    date = models.DateField(db_index=True)
    department = models.ForeignKey("hospital.Department", null=True, on_delete=models.SET_NULL)
    payer = models.CharField(max_length=10, choices=PAYERS)
    service = models.CharField(max_length=10, choices=[("opd", "OPD"), ("ipd", "IPD"), ("package", "Package")], default="opd")
    amount = models.PositiveIntegerField()
    source = models.CharField(max_length=10, default="seed")

    def __str__(self):
        return f"{self.date} {self.payer} {self.amount}"


class TPAClaim(models.Model):
    STATUS = [("pending", "Pending"), ("query", "Query raised"), ("settled", "Settled"), ("rejected", "Rejected")]
    claim_no = models.CharField(max_length=20)
    patient_name = models.CharField(max_length=100)
    insurer = models.CharField(max_length=80)
    amount = models.PositiveIntegerField()
    submitted_on = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS, default="pending")
    settled_on = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["submitted_on"]
        verbose_name = "TPA claim"

    def __str__(self):
        return self.claim_no


class ImportMapping(models.Model):
    REPORTS = [("opd", "OPD register"), ("ipd", "IPD register"), ("collections", "Collections")]
    report_type = models.CharField(max_length=15, choices=REPORTS, unique=True)
    mapping = models.JSONField(default=dict, help_text="our field -> column name in the HIS export")
    updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.get_report_type_display()


class ImportBatch(models.Model):
    report_type = models.CharField(max_length=15)
    filename = models.CharField(max_length=150)
    rows_imported = models.PositiveIntegerField(default=0)
    rows_skipped = models.PositiveIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]
