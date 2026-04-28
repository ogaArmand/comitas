from django.contrib import admin
from .models import PricingConfig

@admin.register(PricingConfig)
class PricingConfigAdmin(admin.ModelAdmin):
    fieldsets = (
        ('Tarifs consultations', {
            'fields': ('teleconsult_fee', 'office_visit_fee', 'home_visit_fee',
                       'followup_fee', 'urgent_fee')
        }),
        ('Frais annexes', {
            'fields': ('dossier_fee', 'prescription_fee', 'vitals_fee', 'tax_rate')
        }),
        ('Informations entreprise', {
            'fields': ('company_name', 'company_address', 'company_phone',
                       'company_email', 'company_tax_id', 'company_rccm')
        }),
    )

    def has_add_permission(self, request):
        return not PricingConfig.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
