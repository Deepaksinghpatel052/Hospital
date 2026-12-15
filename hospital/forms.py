from django import forms

from crm.models import Lead

from .models import Department, Doctor, HealthPackage


class BookingDetailsForm(forms.Form):
    name = forms.CharField(max_length=100, label="Patient name")
    mobile = forms.RegexField(regex=r"^[6-9]\d{9}$", label="Mobile number",
                              error_messages={"invalid": "Enter a 10-digit Indian mobile number."})
    age = forms.IntegerField(min_value=0, max_value=120)
    gender = forms.ChoiceField(choices=[("M", "Male"), ("F", "Female"), ("O", "Other")])
    visit_type = forms.ChoiceField(choices=[("new", "New patient"), ("followup", "Returning patient")])


class EnquiryForm(forms.Form):
    name = forms.CharField(max_length=100)
    mobile = forms.RegexField(regex=r"^[6-9]\d{9}$", error_messages={"invalid": "Enter a 10-digit mobile number."})
    kind = forms.ChoiceField(choices=[("enquiry", "Enquiry"), ("callback", "Call-back")], widget=forms.HiddenInput)
    enquiry_type = forms.ChoiceField(choices=Lead.ENQUIRY, required=False)
    department = forms.ModelChoiceField(Department.objects.all(), required=False)
    package = forms.ModelChoiceField(HealthPackage.objects.all(), required=False)
    message = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}), required=False, max_length=1000)


class RegisterForm(forms.Form):
    name = forms.CharField(max_length=100)
    mobile = forms.RegexField(regex=r"^[6-9]\d{9}$", error_messages={"invalid": "Enter a 10-digit mobile number."})
    age = forms.IntegerField(min_value=0, max_value=120)
    gender = forms.ChoiceField(choices=[("M", "Male"), ("F", "Female"), ("O", "Other")])
    doctor = forms.ModelChoiceField(Doctor.objects.filter(active=True))
