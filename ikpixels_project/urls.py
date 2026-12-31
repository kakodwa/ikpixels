from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include

from ikpixels_project.admin_dashboard import patch_admin_dashboard

patch_admin_dashboard()

admin.site.site_header = "IKPixels Investment Administration"
admin.site.site_title = "IKPixels Admin Portal"
admin.site.index_title = "Manage Portfolio Projects, Services & Client Enquiries"

urlpatterns = [
    path("admin/", admin.site.urls),

    path("", include("core.urls")),
    path("accounts/", include("accounts.urls")),
    path("hosting/", include("hosting.urls")),
    path("billing/", include("billing.urls")),
    path("payments/", include("payments.urls")),
    path("support/", include("support.urls")),
    path("portal/", include("wallet.urls")),
    path("api/", include("ai_video.urls")),

]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
