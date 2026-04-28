from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework_simplejwt.views import TokenRefreshView
from apps.accounts.views import CustomTokenObtainPairView

urlpatterns = [
    # Admin Django
    path('admin/', admin.site.urls),
  # Web
    # path('', include('apps.web.urls')),
    path('', include('apps.web.urls', namespace='web')),  # vitrine en premier
    # Auth JWT
    path('api/auth/login/', CustomTokenObtainPairView.as_view(), name='token_obtain'),
    path('api/auth/refresh/', TokenRefreshView.as_view(), name='token_refresh'),

    # Apps
    path('api/accounts/',      include('apps.accounts.urls')),
    path('api/patients/',      include('apps.patients.urls')),
    path('api/appointments/',  include('apps.appointments.urls')),  # ✅ remettre comme avant
    path('api/consultations/', include('apps.consultations.urls')),
    path('api/prescriptions/', include('apps.prescriptions.urls')),
    path('api/invoices/',      include('apps.invoices.urls')),
    path('api/products/',      include('apps.products.urls')),
    path('api/notifications/', include('apps.notifications.urls')),
    path('api/doctors/',       include('apps.doctors.urls')),
    path('api/tracking/',      include('apps.tracking.urls')),
    path("api/accounting/", include("apps.accounting.urls")),
    # Documentation
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/',   SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),

  

] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
