"""All role checks live here. Every internal view and AJAX endpoint uses `module_required`."""
from functools import wraps

from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.http import JsonResponse
from django.shortcuts import render

from config import demo_config as C

MODULE_ROLES = {m[0]: m[4] for m in C.MODULES}
MODULE_ROLES["kb"] = ["admin"]


def user_role(user):
    if not user or not user.is_authenticated:
        return "patient"
    if user.is_superuser:
        return "admin"
    g = user.groups.first()
    return g.name if g else "patient"


def can_access(user, module):
    roles = MODULE_ROLES.get(module, [])
    if "*" in roles:
        return True
    role = user_role(user)
    return role == "admin" or role in roles


def module_enabled(module):
    from core.models import ModuleSwitch
    sw = ModuleSwitch.objects.filter(key=module).first()
    return sw.enabled if sw else True


def module_required(module):
    def deco(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            is_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"
            public = "*" in MODULE_ROLES.get(module, [])
            if not public and not request.user.is_authenticated:
                if is_ajax:
                    return JsonResponse({"ok": False, "error": "Please log in."}, status=401)
                return redirect_to_login(request.get_full_path(), settings.LOGIN_URL)
            if not can_access(request.user, module):
                if is_ajax:
                    return JsonResponse({"ok": False, "error": "Your role cannot open this module."}, status=403)
                return render(request, "core/forbidden.html", {"module": module}, status=403)
            if not module_enabled(module):
                return render(request, "core/disabled.html", {"module": module}, status=403)
            return view(request, *args, **kwargs)
        return wrapper
    return deco
