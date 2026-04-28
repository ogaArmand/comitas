from django.contrib import admin
from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display   = ['title', 'user', 'notif_type', 'is_read', 'created_at']
    list_filter    = ['notif_type', 'is_read', 'created_at']
    search_fields  = ['title', 'message', 'user__email']
    readonly_fields= ['created_at']
    actions        = ['mark_read']

    @admin.action(description='Marquer comme lues')
    def mark_read(self, request, queryset):
        queryset.update(is_read=True)
