from django.contrib import admin
from .models import Invoice, InvoiceItem


class InvoiceItemInline(admin.TabularInline):
    model  = InvoiceItem
    extra  = 1
    fields = ['description', 'quantity', 'unit_price', 'order']


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display   = ['reference', 'patient', 'status', 'payment_method', 'total', 'created_at']
    list_filter    = ['status', 'payment_method', 'created_at']
    search_fields  = ['reference', 'patient__first_name', 'patient__last_name']
    readonly_fields= ['reference', 'subtotal', 'tax_amount', 'total', 'created_at', 'updated_at']
    inlines        = [InvoiceItemInline]
    fieldsets = (
        ('Facture', {'fields': ('reference', 'patient', 'consultation', 'status')}),
        ('Paiement', {'fields': ('payment_method', 'paid_at', 'due_date')}),
        ('Montants', {'fields': ('tax_rate', 'discount', 'subtotal', 'tax_amount', 'total')}),
        ('Notes', {'fields': ('notes',)}),
        ('Dates', {'fields': ('created_at', 'updated_at')}),
    )

    actions = ['mark_paid']

    @admin.action(description='Marquer comme payées')
    def mark_paid(self, request, queryset):
        from django.utils import timezone
        queryset.update(status=Invoice.PAID, paid_at=timezone.now())
