from django import forms

from core.utils import validate_upload

from .models import CAPA, AuditFinding, ControlledDocument, Incident, InternalAudit


class _Base(forms.ModelForm):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        for f in self.fields.values():
            f.widget.attrs.setdefault("class", "form-select" if isinstance(f.widget, forms.Select) else "form-control")
            if isinstance(f.widget, forms.DateInput):
                f.widget.input_type = "date"
            if isinstance(f.widget, forms.CheckboxInput):
                f.widget.attrs["class"] = "form-check-input"

    def clean(self):
        c = super().clean()
        for k, v in c.items():
            if hasattr(v, "size") and hasattr(v, "name") and v:
                validate_upload(v)
        return c


class DateInput(forms.DateInput):
    input_type = "date"


class IncidentForm(_Base):
    class Meta:
        model = Incident
        fields = ["incident_type", "location", "severity", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class CAPAForm(_Base):
    class Meta:
        model = CAPA
        fields = ["title", "corrective_action", "preventive_action", "owner", "due_date"]
        widgets = {"due_date": DateInput(), "corrective_action": forms.Textarea(attrs={"rows": 2}),
                   "preventive_action": forms.Textarea(attrs={"rows": 2})}


class DocumentForm(_Base):
    class Meta:
        model = ControlledDocument
        fields = ["doc_no", "title", "doc_type", "department", "owner", "version", "approval_status",
                  "effective_date", "next_review_date", "file"]
        widgets = {"effective_date": DateInput(), "next_review_date": DateInput()}


class AuditForm(_Base):
    class Meta:
        model = InternalAudit
        fields = ["title", "area", "auditor", "scheduled_date", "checklist"]
        widgets = {"scheduled_date": DateInput(), "checklist": forms.Textarea(attrs={"rows": 3})}


class FindingForm(_Base):
    class Meta:
        model = AuditFinding
        fields = ["text", "severity"]
