from django.contrib import admin
from django.utils import timezone
from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display   = ['patient', 'specialty', 'appt_type', 'status',
                      'scheduled_at', 'doctor_profile', 'needs_assignment']
    list_filter    = ['status', 'appt_type', 'scheduled_at', 'specialty']
    search_fields  = ['patient__first_name', 'patient__last_name', 'patient__reference']
    readonly_fields= ['created_at', 'updated_at', 'assigned_at', 'assigned_by']
    date_hierarchy = 'scheduled_at'
    raw_id_fields  = ['patient', 'doctor', 'doctor_profile', 'specialty']

    fieldsets = (
        ('Rendez-vous', {
            'fields': ('patient', 'specialty', 'appt_type', 'status', 'scheduled_at', 'duration_min', 'notes')
        }),
        ('Médecin attribué', {
            'fields': ('doctor', 'doctor_profile', 'assigned_at', 'assigned_by')
        }),
        ('Localisation patient', {
            'fields': ('patient_latitude', 'patient_longitude', 'patient_address'),
            'classes': ('collapse',)
        }),
        ('Dates', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    actions = ['assign_doctor', 'mark_confirmed', 'mark_cancelled']

    @admin.display(description='À attribuer', boolean=True)
    def needs_assignment(self, obj):
        return obj.needs_assignment

    @admin.action(description='Confirmer les RDV sélectionnés')
    def mark_confirmed(self, request, queryset):
        queryset.update(status=Appointment.CONFIRMED)

    @admin.action(description='Annuler les RDV sélectionnés')
    def mark_cancelled(self, request, queryset):
        queryset.update(status=Appointment.CANCELLED)
