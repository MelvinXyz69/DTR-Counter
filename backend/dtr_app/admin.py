from django.contrib import admin

from .models import DTRRecord


@admin.register(DTRRecord)
class DTRRecordAdmin(admin.ModelAdmin):
    list_display = (
        "work_date",
        "time_in",
        "time_out",
        "accredited_hours",
        "worked_hours",
        "credited_hours",
    )
    ordering = ("-work_date",)
