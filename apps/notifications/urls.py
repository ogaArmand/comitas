from rest_framework.routers import DefaultRouter
from django.urls import path
from .views import NotificationViewSet, register_fcm_token

router = DefaultRouter()
router.register(r'', NotificationViewSet, basename='notification')

# ✅ fcm-token AVANT router.urls
urlpatterns = [
    path('fcm-token/', register_fcm_token, name='fcm-token'),
] + router.urls