from django.contrib import admin

from .models import Event, Organization, Registration

admin.site.register(Organization)
admin.site.register(Registration)


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("name", "org", "date", "status")
    list_filter = ("status",)
    actions = ["take_down"]

    @admin.action(description="Take down (set to draft)")
    def take_down(self, request, queryset):
        queryset.update(status="draft")
