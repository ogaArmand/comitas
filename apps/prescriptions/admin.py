from django.contrib import admin
from .models import Prescription, PrescriptionItem


class PrescriptionItemInline(admin.TabularInline):
    model  = PrescriptionItem
    extra  = 1
    fields = ['medication', 'dosage', 'duration', 'instructions', 'order']


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display  = ['reference', 'consultation', 'doctor', 'valid_until', 'created_at']
    list_filter   = ['created_at']
    search_fields = ['reference', 'consultation__patient__first_name', 'consultation__patient__last_name']
    inlines       = [PrescriptionItemInline]
    readonly_fields = ['reference', 'created_at']
