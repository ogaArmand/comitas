from django.urls import path
from . import views

app_name = "hr"

urlpatterns = [
    path("staff/", views.HRStaffListView.as_view(), name="staff-list"),
    path("staff/new/", views.HRStaffCreateView.as_view(), name="staff-create"),
    path("staff/<uuid:pk>/edit/", views.HRStaffUpdateView.as_view(), name="staff-update"),
]