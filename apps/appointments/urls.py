from rest_framework.routers import DefaultRouter
from django.urls import path
from apps.api.views import AppointmentViewSet

router = DefaultRouter()
router.register(r'', AppointmentViewSet, basename='appointment')

urlpatterns = [
    # ✅ Route explicite pour my-missions
    path('my-missions/',
         AppointmentViewSet.as_view({'get': 'my_missions'}),
         name='appointment-my-missions'),
] + router.urls