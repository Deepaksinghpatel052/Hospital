import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.views import LoginView
from django.core.management import call_command
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from config import demo_config as C
from core.models import InterestLog
from core.permissions import user_role
from core.utils import wa_link

ROLE_MAP = {r[0]: r for r in C.ROLES}


def hub(request):
    return render(request, "core/hub.html")


def _safe_next(request, fallback):
    nxt = request.POST.get("next") or request.GET.get("next")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        return nxt
    return fallback


@require_POST
def switch_role(request, role):
    """Demo only: one click to log in as the role's demo user."""
    if not settings.DEMO_MODE or role not in ROLE_MAP:
        raise Http404
    _, label, username, home, _ = ROLE_MAP[role]
    if role == "patient":
        logout(request)
    else:
        user = get_user_model().objects.filter(username=username).first()
        if not user:
            messages.error(request, "Demo users are missing. Run: python manage.py seed_demo")
            return redirect("core:hub")
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"ok": True, "role": role})
    return redirect(_safe_next(request, reverse(home)))


@require_POST
def reset_demo(request):
    if not settings.DEMO_MODE or user_role(request.user) != "admin":
        return JsonResponse({"ok": False, "error": "Only the Admin role can reset the demo."}, status=403)
    call_command("reset_demo", verbosity=0)
    user = get_user_model().objects.get(username="admin")
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    messages.success(request, "Demo data restored.")
    return redirect("core:hub")


@require_POST
def interest(request):
    key = request.POST.get("feature", "")[:60]
    label = dict((k, l) for k, l, *_ in C.LOCKED_FEATURES).get(key, key)
    InterestLog.objects.create(feature=label, role=user_role(request.user))
    msg = f"Hi, I saw the hospital suite demo and I'm interested in: {label}. Please share details."
    return JsonResponse({"ok": True, "wa": wa_link(settings.PRESENTER_WHATSAPP, msg)})


def tour_steps(request):
    path = settings.BASE_DIR / "static" / C.TOUR_STEPS_FILE
    data = json.loads(path.read_text(encoding="utf-8"))
    return JsonResponse(data)


class DemoLoginView(LoginView):
    template_name = "core/login.html"
