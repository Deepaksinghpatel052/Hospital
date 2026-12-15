from django.urls import path

from . import views

app_name = "mis"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("charts/", views.chart_data, name="charts"),
    path("summary.pdf", views.summary_pdf, name="summary_pdf"),
    path("summary/preview/", views.summary_preview, name="summary_preview"),
    path("tpa/", views.tpa_claims, name="tpa"),
    path("import/", views.import_start, name="import"),
    path("import/map/", views.import_map, name="import_map"),
    path("import/sample/<str:name>/", views.import_sample, name="import_sample"),
]
