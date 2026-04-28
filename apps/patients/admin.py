from django.contrib import admin
from .models import Patient


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display   = ['reference', 'full_name', 'age', 'gender', 'phone', 'commune', 'is_active', 'created_at']
    list_filter    = ['gender', 'is_active', 'commune']
    search_fields  = ['first_name', 'last_name', 'reference', 'phone']
    readonly_fields= ['reference', 'created_at', 'updated_at']
    fieldsets = (
        ('Identité', {'fields': ('reference', 'first_name', 'last_name', 'date_of_birth', 'gender')}),
        ('Contact', {'fields': ('phone', 'email')}),
        ('Localisation', {'fields': ('address', 'commune', 'city', 'latitude', 'longitude')}),
        ('Médical', {'fields': ('blood_type', 'allergies', 'chronic_diseases', 'emergency_contact_name', 'emergency_contact_phone')}),
        ('Meta', {'fields': ('is_active', 'user', 'created_by', 'created_at', 'updated_at')}),
    )
