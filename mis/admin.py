from django.contrib import admin

from .models import Collection, ImportBatch, ImportMapping, TPAClaim


@admin.register(ImportMapping)
class ImportMappingAdmin(admin.ModelAdmin):
    list_display = ["report_type", "updated"]


@admin.register(TPAClaim)
class TPAClaimAdmin(admin.ModelAdmin):
    list_display = ["claim_no", "patient_name", "insurer", "amount", "submitted_on", "status"]
    list_filter = ["status", "insurer"]


@admin.register(Collection)
class CollectionAdmin(admin.ModelAdmin):
    list_display = ["date", "department", "payer", "service", "amount", "source"]
    list_filter = ["payer", "service", "source"]
    date_hierarchy = "date"


admin.site.register(ImportBatch)
