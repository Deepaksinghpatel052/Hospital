import os
from urllib.parse import quote

from django.core.exceptions import ValidationError

from config import demo_config as C


def wa_link(number, message):
    number = "".join(ch for ch in str(number or "") if ch.isdigit())
    return f"https://wa.me/{number}?text={quote(message)}"


def validate_upload(f, allowed=None):
    allowed = allowed or C.UPLOAD_ALLOWED_EXT
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in allowed:
        raise ValidationError(f"File type {ext} not allowed. Allowed: {', '.join(allowed)}")
    if f.size > C.UPLOAD_MAX_MB * 1024 * 1024:
        raise ValidationError(f"File is larger than {C.UPLOAD_MAX_MB} MB.")
    return f


def render_pdf(template_name, context):
    from io import BytesIO

    from django.template.loader import render_to_string
    from xhtml2pdf import pisa
    html = render_to_string(template_name, context)
    out = BytesIO()
    pisa.CreatePDF(html, dest=out, encoding="utf-8")
    return out.getvalue()
