from rest_framework.routers import DefaultRouter
from apps.api.views import ConsultationViewSet

router = DefaultRouter()
router.register(r'', ConsultationViewSet, basename='consultation')

urlpatterns = router.urls
