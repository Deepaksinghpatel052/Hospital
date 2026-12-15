from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "core"
urlpatterns = [
    path("demo/", views.hub, name="hub"),
    path("demo/role/<str:role>/", views.switch_role, name="switch_role"),
    path("demo/reset/", views.reset_demo, name="reset"),
    path("demo/interest/", views.interest, name="interest"),
    path("demo/tour.json", views.tour_steps, name="tour_steps"),
    path("login/", views.DemoLoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(next_page="/"), name="logout"),
]
