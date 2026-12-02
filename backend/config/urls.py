from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import path, include, re_path
from django.views.static import serve

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/usuarios/', include('usuarios.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
else:
    # Only public profile and portfolio images are served without authentication.
    # Case evidence stays private and is not included in this route.
    urlpatterns += [
        re_path(
            r'^media/(?P<path>(?:usuarios|perfiles|trabajos)/.+)$',
            serve,
            {'document_root': settings.MEDIA_ROOT},
            name='public-media',
        ),
    ]
