from django.contrib.auth import views as auth
from django.urls import path
from django.views.generic import RedirectView

from . import views as v

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="dashboard"), name="home"),
    path("signup/", v.signup, name="signup"),
    path("login/", auth.LoginView.as_view(template_name="form.html",
         extra_context={"title": "Login", "button": "Login"}), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("dashboard/", v.dashboard, name="dashboard"),

    path("events/new/", v.event_save, name="event_create"),
    path("events/<int:pk>/", v.manage, name="manage"),
    path("events/<int:pk>/edit/", v.event_save, name="event_edit"),
    path("events/<int:pk>/status/", v.set_status, name="set_status"),
    path("events/<int:pk>/delete/", v.event_delete, name="event_delete"),
    path("events/<int:pk>/preview/", v.preview, name="preview"),
    path("events/<int:pk>/participants/", v.participants, name="participants"),

    # kind = section | field | ticket
    path("events/<int:pk>/<str:kind>/add/", v.child_edit, name="child_add"),
    path("events/<int:pk>/<str:kind>/<int:obj_id>/edit/", v.child_edit, name="child_edit"),
    path("events/<int:pk>/<str:kind>/<int:obj_id>/delete/", v.child_delete, name="child_delete"),
    path("events/<int:pk>/<str:kind>/<int:obj_id>/move/<str:direction>/", v.child_move, name="child_move"),

    path("event/<slug:slug>/", v.public_event, name="public_event"),   # public link
    path("registered/<str:reg_id>/", v.confirmation, name="confirmation"),
]
