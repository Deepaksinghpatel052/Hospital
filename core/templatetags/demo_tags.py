from datetime import date, datetime
from decimal import Decimal

from django import template
from django.utils.html import format_html

register = template.Library()


def indian_group(n):
    s = str(int(abs(n)))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return ("-" if n < 0 else "") + s


@register.filter
def inr(value):
    """1234567 -> ₹12,34,567"""
    try:
        return "₹" + indian_group(Decimal(value))
    except Exception:
        return value


@register.filter
def inr_short(value):
    """Big amounts as lakh/crore: ₹12.3 L, ₹1.2 Cr"""
    try:
        v = float(value)
    except Exception:
        return value
    if abs(v) >= 1e7:
        return f"₹{v / 1e7:.2f} Cr"
    if abs(v) >= 1e5:
        return f"₹{v / 1e5:.1f} L"
    return "₹" + indian_group(v)


@register.filter
def num(value):
    try:
        return indian_group(value)
    except Exception:
        return value


@register.filter
def dmy(value):
    if isinstance(value, (date, datetime)):
        return value.strftime("%d-%m-%Y")
    return value or ""


@register.simple_tag
def explain(text):
    """An 'i' badge visible only in Explain mode."""
    return format_html('<span class="explain-i" tabindex="0" data-bs-toggle="tooltip" title="{}">i</span>', text)


@register.filter
def get_item(d, key):
    try:
        return d.get(key)
    except Exception:
        return None


STATUS_CLASS = {
    "booked": "info", "arrived": "warning", "in_consultation": "primary", "completed": "success",
    "no_show": "danger", "cancelled": "secondary",
    "vacant": "success", "occupied": "danger", "reserved": "info", "cleaning": "warning", "blocked": "secondary",
    "compliant": "success", "partial": "warning", "non_compliant": "danger", "not_started": "secondary",
    "open": "danger", "in_progress": "warning", "closed": "success", "approved": "success", "draft": "secondary",
    "under_review": "warning", "high": "danger", "medium": "warning", "low": "info", "critical": "danger",
    "new": "info", "contacted": "primary", "booked_appt": "warning", "visited": "success", "converted": "success",
    "lost": "secondary", "pending": "warning", "settled": "success", "query": "info", "rejected": "danger",
    "scheduled": "info", "done": "success",
}


@register.filter
def status_class(value):
    return STATUS_CLASS.get(str(value), "secondary")
