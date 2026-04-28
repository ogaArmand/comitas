from django.urls import path
from rest_framework.routers import DefaultRouter
from apps.api.views import UserViewSet
from .dashboard_view import DashboardView

router = DefaultRouter()
router.register(r'users', UserViewSet, basename='user')

urlpatterns = router.urls + [
    path('dashboard/', DashboardView.as_view(), name='dashboard-stats'),
]
