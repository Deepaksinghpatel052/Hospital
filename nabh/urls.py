from django.urls import path

from . import views

app_name = "nabh"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("chapter/<str:code>/", views.checklist, name="checklist"),
    path("requirement/<int:pk>/", views.requirement_update, name="requirement_update"),
    path("requirement/<int:pk>/evidence/", views.evidence_upload, name="evidence_upload"),
    path("checklist/template/", views.checklist_template, name="checklist_template"),
    path("checklist/import/", views.checklist_import, name="checklist_import"),
    path("documents/", views.documents, name="documents"),
    path("documents/add/", views.document_add, name="document_add"),
    path("documents/<int:pk>/", views.document_detail, name="document"),
    path("audits/", views.audits, name="audits"),
    path("audits/<int:pk>/", views.audit_detail, name="audit"),
    path("capa/", views.capas, name="capas"),
    path("capa/new/", views.capa_create, name="capa_create"),
    path("capa/<int:pk>/", views.capa_update, name="capa_update"),
    path("incidents/", views.incidents, name="incidents"),
    path("incidents/<int:pk>/", views.incident_detail, name="incident"),
    path("indicators/", views.indicators, name="indicators"),
    path("report.pdf", views.report_pdf, name="report_pdf"),
]
