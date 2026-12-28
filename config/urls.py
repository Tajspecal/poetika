from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.shortcuts import redirect
from django.urls import include, path
from django.views.generic import TemplateView

def root(request):
    if request.user.is_authenticated:
        return redirect('accounts:my-profile')
    return redirect('accounts:login')


urlpatterns = [
    path(
        'sw.js',
        TemplateView.as_view(
            template_name='sw.js',
            content_type='application/javascript',
        ),
        name='service-worker',
    ),
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('posts/', include('posts.urls')),
    path('chats/', include('chat.urls')),
    path('', root, name='root'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
