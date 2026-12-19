from django.contrib import admin
from django.urls import path

from .views import health

admin.site.site_header = "Форма · Администрирование"
admin.site.site_title = "Форма"
admin.site.index_title = "Управление спортивными секциями"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health, name="health"),
]
