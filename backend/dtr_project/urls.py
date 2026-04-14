from django.contrib import admin
from django.urls import path

from dtr_app.views import entry_collection, entry_detail, import_entries, summary_view


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/entries/", entry_collection, name="entry-collection"),
    path("api/entries/<int:entry_id>/", entry_detail, name="entry-detail"),
    path("api/import/", import_entries, name="import-entries"),
    path("api/summary/", summary_view, name="summary"),
]
