from django.contrib import admin
from .models import AgentProfile, AgentAvailability

class AgentAvailabilityInline(admin.TabularInline):
    model  = AgentAvailability
    extra  = 1
    fields = ['day_of_week', 'start_time', 'end_time', 'is_active']

@admin.register(AgentProfile)
class AgentProfileAdmin(admin.ModelAdmin):
    list_display  = ['full_name', 'zone', 'communes', 'is_active']
    list_filter   = ['is_active']
    search_fields = ['user__first_name', 'user__last_name']
    inlines       = [AgentAvailabilityInline]

@admin.register(AgentAvailability)
class AgentAvailabilityAdmin(admin.ModelAdmin):
    list_display = ['agent', 'get_day_of_week_display', 'start_time', 'end_time', 'is_active']
    list_filter  = ['day_of_week', 'is_active']
