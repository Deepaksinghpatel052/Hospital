import threading

_local = threading.local()


def get_current_user():
    return getattr(_local, "user", None)


class CurrentUserMiddleware:
    """Remembers the request user so the audit log can record who changed what."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        _local.user = request.user if getattr(request, "user", None) and request.user.is_authenticated else None
        try:
            return self.get_response(request)
        finally:
            _local.user = None
