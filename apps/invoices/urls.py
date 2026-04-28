from rest_framework.routers import DefaultRouter
from apps.api.views import InvoiceViewSet

router = DefaultRouter()
router.register(r'', InvoiceViewSet, basename='invoice')

urlpatterns = router.urls
