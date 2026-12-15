from django.urls import path

from . import views

app_name = "crm"
urlpatterns = [
    path("", views.pipeline, name="pipeline"),
    path("lead/new/", views.create, name="create"),
    path("lead/<int:pk>/", views.detail, name="detail"),
    path("lead/<int:pk>/move/", views.move, name="move"),
    path("lead/<int:pk>/call/", views.log_call, name="log_call"),
    path("followups/", views.followups, name="followups"),
    path("report/", views.report, name="report"),
    path("automations/", views.automations, name="automations"),
    path("automations/<int:pk>/toggle/", views.automation_toggle, name="automation_toggle"),
    path("automations/<int:pk>/save/", views.automation_save, name="automation_save"),
    path("automations/run/<str:key>/", views.automation_run, name="automation_run"),
]
