from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from hospital.sitemaps import SITEMAPS

admin.site.site_header = "Hospital Suite – Admin panel"
admin.site.site_title = "Admin panel"
admin.site.index_title = "Settings, content and users"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
    path("", include("hospital.urls")),
    path("crm/", include("crm.urls")),
    path("mis/", include("mis.urls")),
    path("nabh/", include("nabh.urls")),
    path("assistant/", include("assistant.urls")),
    path("sitemap.xml", sitemap, {"sitemaps": SITEMAPS}, name="sitemap"),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
