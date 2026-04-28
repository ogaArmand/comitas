from rest_framework.routers import DefaultRouter
from apps.api.views import PrescriptionViewSet

router = DefaultRouter()
router.register(r'', PrescriptionViewSet, basename='prescription')

urlpatterns = router.urls
