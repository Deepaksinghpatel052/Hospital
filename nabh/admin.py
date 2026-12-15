from django.contrib import admin

from .models import (CAPA, AuditFinding, Chapter, ControlledDocument, DocumentVersion, Incident, Indicator,
                     IndicatorValue, InternalAudit, Requirement)


@admin.register(Chapter)
class ChapterAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "order"]
    list_editable = ["order"]


@admin.register(Requirement)
class RequirementAdmin(admin.ModelAdmin):
    list_display = ["code", "chapter", "summary", "owner_person", "status", "due_date"]
    list_filter = ["chapter", "status"]


class VersionInline(admin.TabularInline):
    model = DocumentVersion
    extra = 0


@admin.register(ControlledDocument)
class DocAdmin(admin.ModelAdmin):
    list_display = ["doc_no", "title", "version", "approval_status", "next_review_date", "is_current"]
    inlines = [VersionInline]


class ValueInline(admin.TabularInline):
    model = IndicatorValue
    extra = 0


@admin.register(Indicator)
class IndicatorAdmin(admin.ModelAdmin):
    list_display = ["name", "unit", "target", "higher_is_better"]
    inlines = [ValueInline]


admin.site.register([CAPA, AuditFinding, Incident, InternalAudit])
