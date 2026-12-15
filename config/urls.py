from django.conf import settings
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path, re_path
from django.views.static import serve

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
]

# Local computer without Nginx (SERVE_FILES=True): Django serves static and media files itself.
# On the server SERVE_FILES=False and Nginx serves them straight from the folders.
if settings.SERVE_FILES:
    urlpatterns += [
        re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
        re_path(r"^static/(?P<path>.*)$", serve, {"document_root": settings.STATIC_ROOT}),
    ]
