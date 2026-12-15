from django.contrib import admin

from .models import (FAQ, Admission, Appointment, Banner, Bed, Department, Doctor, DoctorLeave, DoctorSchedule,
                     HealthPackage, Holiday, Patient, Review, Ward)


class ScheduleInline(admin.TabularInline):
    model = DoctorSchedule
    extra = 0


class LeaveInline(admin.TabularInline):
    model = DoctorLeave
    extra = 0


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ["name", "department", "qualifications", "slot_minutes", "consultation_fee", "active"]
    list_filter = ["department", "gender", "active"]
    search_fields = ["name"]
    inlines = [ScheduleInline, LeaveInline]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ["name", "icon", "order"]
    list_editable = ["order"]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ["appt_id", "patient", "doctor", "date", "time", "status", "source", "token_no"]
    list_filter = ["status", "source", "department", "date"]
    search_fields = ["appt_id", "patient__name", "patient__mobile"]
    raw_id_fields = ["patient"]
    date_hierarchy = "date"


class BedInline(admin.TabularInline):
    model = Bed
    extra = 0


@admin.register(Ward)
class WardAdmin(admin.ModelAdmin):
    list_display = ["name", "ward_type", "floor", "daily_rate"]
    inlines = [BedInline]


@admin.register(Admission)
class AdmissionAdmin(admin.ModelAdmin):
    list_display = ["patient", "ward", "bed", "admitted_on", "expected_discharge", "discharged_on", "payer_type"]
    list_filter = ["ward", "payer_type"]
    raw_id_fields = ["patient", "bed"]


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ["uhid", "name", "mobile", "age", "gender"]
    search_fields = ["uhid", "name", "mobile"]


@admin.register(HealthPackage)
class PackageAdmin(admin.ModelAdmin):
    list_display = ["name", "price", "order"]
    prepopulated_fields = {"slug": ["name"]}


admin.site.register([FAQ, Review, Banner, Holiday, DoctorLeave])
