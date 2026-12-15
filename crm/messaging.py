"""Simulated messaging: renders a template, writes the automation log and returns a wa.me link. Nothing is sent."""
from core.models import HospitalSettings
from core.utils import wa_link

from .models import AutomationLog, MessageTemplate


def send(key, recipient, mobile, trigger="manual", force=False, **ctx):
    t = MessageTemplate.objects.filter(key=key).first()
    if not t or (not t.enabled and not force):
        return None
    hs = HospitalSettings.get()
    ctx.setdefault("hospital", hs.name)
    ctx.setdefault("phone", hs.phone)
    ctx.setdefault("name", recipient)
    msg = t.render(**ctx)
    log = AutomationLog.objects.create(template_key=key, template_name=t.name, recipient=recipient,
                                       mobile=mobile, message=msg, trigger=trigger)
    return {"message": msg, "wa": wa_link("91" + str(mobile)[-10:], msg), "log_id": log.id}
