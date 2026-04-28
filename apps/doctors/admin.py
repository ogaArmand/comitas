from django.contrib import admin
from .models import Specialty, DoctorProfile, DoctorAvailability, DoctorSlot


@admin.register(Specialty)
class SpecialtyAdmin(admin.ModelAdmin):
    list_display   = ['name', 'is_active', 'order']
    list_editable  = ['is_active', 'order']
    search_fields  = ['name']


class DoctorAvailabilityInline(admin.TabularInline):
    model  = DoctorAvailability
    extra  = 1
    fields = ['day_of_week', 'start_time', 'end_time', 'slot_duration_minutes', 'is_active']


@admin.register(DoctorProfile)
class DoctorProfileAdmin(admin.ModelAdmin):
    list_display   = ['full_name', 'doctor_type', 'country', 'get_specialties',
                      'consultation_types', 'consultation_fee',
                      'home_visit_fee', 'is_active']
    list_filter    = ['doctor_type', 'consultation_types', 'is_active', 'specialties']
    list_editable  = ['is_active']
    search_fields  = ['user__first_name', 'user__last_name', 'user__email']
    filter_horizontal = ['specialties']
    inlines        = [DoctorAvailabilityInline]
    readonly_fields = ['created_at']
    fields         = [
        'user', 'doctor_type', 'country',       # ← nouveaux en premier
        'specialties', 'consultation_types',
        'license_number', 'bio', 'experience_years',
        'consultation_fee', 'home_visit_fee',
        'is_active', 'created_at',
    ]

    @admin.display(description='Spécialités')
    def get_specialties(self, obj):
        return ', '.join(obj.specialties_list) or '—'


@admin.register(DoctorAvailability)
class DoctorAvailabilityAdmin(admin.ModelAdmin):
    list_display = ['doctor', 'get_day_of_week_display', 'start_time', 'end_time',
                    'slot_duration_minutes', 'is_active']
    list_filter  = ['day_of_week', 'is_active', 'doctor']


@admin.register(DoctorSlot)
class DoctorSlotAdmin(admin.ModelAdmin):
    list_display = ['doctor', 'date', 'start_time', 'end_time', 'status']
    list_filter  = ['status', 'date', 'doctor']
    date_hierarchy = 'date'
