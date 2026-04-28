from rest_framework.routers import DefaultRouter
from .views import AgentProfileViewSet

router = DefaultRouter()
router.register(r'', AgentProfileViewSet, basename='agent')

urlpatterns = router.urls
