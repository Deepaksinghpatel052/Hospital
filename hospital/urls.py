from django.urls import include, path

from . import views_internal as vi
from . import views_website as vw

website = [
    path("", vw.home, name="home"),
    path("departments/", vw.departments, name="departments"),
    path("departments/<slug:slug>/", vw.department_detail, name="department"),
    path("doctors/", vw.doctors, name="doctors"),
    path("doctors/<slug:slug>/", vw.doctor_detail, name="doctor"),
    path("packages/", vw.packages, name="packages"),
    path("contact/", vw.contact, name="contact"),
    path("enquiry/", vw.enquiry, name="enquiry"),
    path("book/", vw.book_page, name="book"),
    path("book/submit/", vw.book_submit, name="book_submit"),
    path("book/demo-confirmation/", vw.book_demo_confirmation, name="book_demo_confirmation"),
    path("book/done/<str:appt_id>/", vw.book_done, name="book_done"),
    path("book/ics/<str:appt_id>/", vw.book_ics, name="book_ics"),
    path("api/doctors/", vw.api_doctors, name="api_doctors"),
    path("api/days/", vw.api_days, name="api_days"),
    path("api/slots/", vw.api_slots, name="api_slots"),
]
internal = [
    path("opd/", vi.opd_board, name="opd_board"),
    path("opd/<int:pk>/status/", vi.opd_status, name="opd_status"),
    path("opd/<int:pk>/token/", vi.opd_token, name="opd_token"),
    path("opd/<int:pk>/reschedule/", vi.opd_reschedule, name="opd_reschedule"),
    path("opd/register/", vi.opd_register, name="opd_register"),
    path("opd/no-shows/", vi.no_shows, name="no_shows"),
    path("opd/no-shows/<int:pk>/message/", vi.no_show_message, name="no_show_message"),
    path("opd/tokens/", vi.token_display, name="token_display"),
    path("opd/tokens/data/", vi.token_data, name="token_data"),
    path("opd/doctor/", vi.doctor_queue, name="doctor_queue"),
    path("opd/doctor/<int:doctor_id>/next/", vi.doctor_call_next, name="doctor_call_next"),
    path("opd/doctor/complete/<int:pk>/", vi.doctor_complete, name="doctor_complete"),
    path("beds/", vi.bed_board, name="bed_board"),
    path("beds/<int:pk>/", vi.bed_detail, name="bed_detail"),
    path("beds/<int:pk>/action/", vi.bed_action, name="bed_action"),
    path("beds/admissions/", vi.admissions, name="admissions"),
]
urlpatterns = [path("", include((website, "website"))), path("", include((internal, "hospital")))]
