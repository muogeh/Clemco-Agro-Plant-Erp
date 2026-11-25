"""
URL configuration for config project.
"""

from django.contrib import admin
from django.urls import include, path
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
    path("inventory/", include("inventory.urls")),
    path("receiving/", include("receiving.urls")),
    path("quality/", include("quality.urls")),
    path("weighbridge/", include("weighbridge.urls")),
    path("procurement/", include("procurement.urls")),
]

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )