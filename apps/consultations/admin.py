from django.contrib import admin
from .models import Consultation, VitalSigns


@admin.register(VitalSigns)
class VitalSignsAdmin(admin.ModelAdmin):
    list_display  = ['recorded_at', 'blood_pressure', 'heart_rate', 'temperature', 'blood_glucose', 'bmi']
    readonly_fields = ['recorded_at', 'bmi', 'blood_pressure']


@admin.register(Consultation)
class ConsultationAdmin(admin.ModelAdmin):
    list_display   = ['reference', 'patient', 'doctor', 'chief_complaint', 'consulted_at']
    list_filter    = ['consulted_at']
    search_fields  = ['reference', 'patient__first_name', 'patient__last_name', 'chief_complaint']
    readonly_fields= ['reference', 'consulted_at', 'updated_at']
    raw_id_fields  = ['patient', 'doctor', 'appointment', 'vital_signs']
    fieldsets = (
        ('Consultation', {'fields': ('reference', 'patient', 'doctor', 'appointment')}),
        ('Clinique', {'fields': ('chief_complaint', 'clinical_notes', 'diagnosis', 'treatment_plan')}),
        ('Mesures', {'fields': ('vital_signs',)}),
        ('Dates', {'fields': ('consulted_at', 'updated_at')}),
    )
