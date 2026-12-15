from django.contrib import admin

from .models import AutomationLog, CallLog, Lead, MessageTemplate


class CallInline(admin.TabularInline):
    model = CallLog
    extra = 0


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = ["name", "mobile", "source", "stage", "follow_up_date", "created"]
    list_filter = ["source", "stage"]
    search_fields = ["name", "mobile"]
    inlines = [CallInline]


@admin.register(MessageTemplate)
class TemplateAdmin(admin.ModelAdmin):
    list_display = ["name", "key", "enabled", "is_automation"]
    list_editable = ["enabled"]


@admin.register(AutomationLog)
class AutomationLogAdmin(admin.ModelAdmin):
    list_display = ["created", "template_name", "recipient", "mobile", "trigger"]
    list_filter = ["template_key"]
