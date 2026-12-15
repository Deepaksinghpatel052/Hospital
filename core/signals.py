from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from core.middleware import get_current_user

AUDITED = {"HospitalSettings", "ModuleSwitch", "Department", "Doctor", "DoctorSchedule", "DoctorLeave", "Holiday",
           "Patient", "Appointment", "Ward", "Bed", "Admission", "HealthPackage", "FAQ", "Review", "Lead",
           "MessageTemplate", "Chapter", "Requirement", "ControlledDocument", "InternalAudit", "AuditFinding",
           "CAPA", "Incident", "Indicator", "IndicatorValue", "KnowledgeDoc", "ImportMapping", "User", "Collection"}


def _log(instance, action):
    from core.models import AuditLog
    user = get_current_user()
    if user is None:  # seeding / commands are not audited
        return
    name = instance.__class__.__name__
    if name not in AUDITED:
        return
    AuditLog.objects.create(user=user, action=action, model=name, object_id=str(instance.pk)[:40],
                            description=str(instance)[:250])


@receiver(post_save)
def on_save(sender, instance, created, **kwargs):
    _log(instance, "create" if created else "update")


@receiver(post_delete)
def on_delete(sender, instance, **kwargs):
    _log(instance, "delete")
