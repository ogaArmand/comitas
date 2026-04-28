from django.db import models
from django.conf import settings
import uuid


import uuid
from decimal import Decimal
from django.db import models


class Invoice(models.Model):
    PENDING   = 'pending'
    PAID      = 'paid'
    CANCELLED = 'cancelled'
    REFUNDED  = 'refunded'
    STATUS_CHOICES = [
        (PENDING,   'En attente'),
        (PAID,      'Payée'),
        (CANCELLED, 'Annulée'),
        (REFUNDED,  'Remboursée'),
    ]

    MOBILE_MONEY  = 'mobile_money'
    CARD          = 'card'
    WAVE          = 'wave'
    BANK_TRANSFER = 'bank_transfer'
    CASH          = 'cash'
    PAYMENT_CHOICES = [
        (MOBILE_MONEY,  'Mobile Money'),
        (CARD,          'Carte bancaire'),
        (WAVE,          'Wave'),
        (BANK_TRANSFER, 'Virement'),
        (CASH,          'Espèces'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference = models.CharField(max_length=25, unique=True, editable=False)
    consultation = models.OneToOneField(
        'consultations.Consultation',
        on_delete=models.CASCADE,
        related_name='invoice'
    )
    patient = models.ForeignKey(
        'patients.Patient',
        on_delete=models.CASCADE,
        related_name='invoices'
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=PENDING)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_CHOICES, blank=True)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('18.00'))
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    paid_at = models.DateTimeField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Facture'
        verbose_name_plural = 'Factures'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.reference} - {self.patient}"

    def save(self, *args, **kwargs):
        if not self.reference:
            from datetime import date
            count = Invoice.objects.count() + 1
            self.reference = f"FACT-{date.today().year}-{count:04d}"
        super().save(*args, **kwargs)

    @property
    def subtotal(self):
        return sum((item.total for item in self.items.all()), Decimal('0.00'))

    @property
    def tax_amount(self):
        return (self.subtotal * self.tax_rate) / Decimal('100.00')

    @property
    def total(self):
        return self.subtotal + self.tax_amount - self.discount


import uuid
from decimal import Decimal
from django.db import models


class InvoiceItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='items')
    description = models.CharField(max_length=300)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f"{self.description} - {self.invoice.reference}"

    @property
    def total(self):
        return Decimal(self.quantity) * self.unit_price
