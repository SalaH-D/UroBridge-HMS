from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("patients/", include("patients.urls")),
    path("appointments/", include("appointments.urls")),
    path("billing/", include("billing.urls")),
    path("pharmacy/", include("pharmacy.urls")),
    path("lab/", include("lab.urls")),
    path("wards/", include("wards.urls")),
    path("ai/", include("ai.urls")),
     path("reports/", include("reports.urls")),
    path("", include("accounts.urls")),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)