from rest_framework.routers import DefaultRouter
from .views import SpecialtyViewSet, DoctorProfileViewSet

router = DefaultRouter()
router.register(r'specialties', SpecialtyViewSet, basename='specialty')
router.register(r'', DoctorProfileViewSet, basename='doctor')

urlpatterns = router.urls
