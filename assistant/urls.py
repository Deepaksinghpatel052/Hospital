from django.urls import path

from . import views

app_name = "assistant"
urlpatterns = [
    path("", views.simulator, name="simulator"),
    path("send/", views.send, name="send"),
    path("reset/", views.reset, name="reset"),
    path("knowledge/", views.knowledge, name="knowledge"),
]
