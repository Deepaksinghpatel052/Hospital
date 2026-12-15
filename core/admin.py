from django.contrib import admin

from .models import AuditLog, HospitalSettings, InterestLog, ModuleSwitch


@admin.register(HospitalSettings)
class HospitalSettingsAdmin(admin.ModelAdmin):
    fieldsets = [("Identity", {"fields": ["name", "tagline", "logo", "city", "address", "partner_name"]}),
                 ("Contact", {"fields": ["phone", "emergency_number", "whatsapp", "email"]}),
                 ("Hospital", {"fields": ["bed_count", "opd_timings", "visiting_hours", "departments_text", "nabh_status", "nabh_assessment_date"]}),
                 ("Brand colours", {"fields": ["primary_color", "accent_color"]})]

    def has_add_permission(self, request):
        return not HospitalSettings.objects.exists()


@admin.register(ModuleSwitch)
class ModuleSwitchAdmin(admin.ModelAdmin):
    list_display = ["label", "key", "enabled"]
    list_editable = ["enabled"]


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ["created", "user", "action", "model", "object_id", "description"]
    list_filter = ["action", "model", "user"]
    search_fields = ["description"]

    def has_change_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request):
        return False


@admin.register(InterestLog)
class InterestLogAdmin(admin.ModelAdmin):
    list_display = ["created", "feature", "role"]
