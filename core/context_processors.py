from django.conf import settings
from django.urls import reverse

from config import demo_config as C
from core.models import HospitalSettings, ModuleSwitch
from core.permissions import can_access, user_role


def demo(request):
    hs = HospitalSettings.get()
    role = user_role(request.user)
    switches = {s.key: s.enabled for s in ModuleSwitch.objects.all()}
    modules = []
    for key, label, icon, url, roles, line, problem in C.MODULES:
        if not switches.get(key, True):
            continue
        modules.append({"key": key, "label": label, "icon": icon, "url": reverse(url), "line": line,
                        "problem": problem, "allowed": can_access(request.user, key),
                        "role": "patient" if key in ("website", "assistant") else (roles[0] if roles[0] != "*" else "admin")})
    return {
        "H": hs,
        "CFG": C,
        "DEMO_MODE": settings.DEMO_MODE,
        "AI_MOCK": settings.AI_MOCK,
        "PARTNER_NAME": hs.partner_name or settings.PARTNER_NAME,
        "PRESENTER_WHATSAPP": settings.PRESENTER_WHATSAPP,
        "current_role": role,
        "roles": C.ROLES,
        "nav_modules": modules,
        "locked_features": C.LOCKED_FEATURES,
    }
