# apps/accounting/purchase_order_models.py
# ── À ajouter dans apps/accounting/models.py ──────────────────────────────────
"""
Ajouter ces deux classes à la fin de apps/accounting/models.py
puis exécuter :
    python manage.py makemigrations accounting
    python manage.py migrate
"""

from decimal import Decimal
import uuid
from django.db import models
from django.conf import settings


class PurchaseOrder(models.Model):
    """
    Bon de commande / Bon d'achat.

    Workflow :
        draft → approved → ordered → received → invoiced → paid → cancelled
    """

    # ── Statuts ───────────────────────────────────────────────────────────────
    DRAFT     = 'draft'
    APPROVED  = 'approved'
    ORDERED   = 'ordered'
    RECEIVED  = 'received'
    INVOICED  = 'invoiced'
    PAID      = 'paid'
    CANCELLED = 'cancelled'

    STATUS_CHOICES = [
        (DRAFT,     'Brouillon'),
        (APPROVED,  'Approuvé'),
        (ORDERED,   'Commandé'),
        (RECEIVED,  'Réceptionné'),
        (INVOICED,  'Facturé'),
        (PAID,      'Payé'),
        (CANCELLED, 'Annulé'),
    ]

    # ── Modes de paiement ─────────────────────────────────────────────────────
    CASH          = 'cash'
    MOBILE_MONEY  = 'mobile_money'
    WAVE          = 'wave'
    BANK_TRANSFER = 'bank_transfer'
    CARD          = 'card'
    PAYMENT_CHOICES = [
        (CASH,          'Espèces'),
        (MOBILE_MONEY,  'Mobile Money'),
        (WAVE,          'Wave'),
        (BANK_TRANSFER, 'Virement bancaire'),
        (CARD,          'Carte bancaire'),
    ]

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference   = models.CharField(max_length=30, unique=True, editable=False)

    # Fournisseur obligatoire
    supplier    = models.ForeignKey(
        'ThirdParty',
        on_delete=models.PROTECT,
        related_name='purchase_orders',
        limit_choices_to={'third_party_type': 'supplier'},
        verbose_name='Fournisseur',
    )

    status          = models.CharField(max_length=20, choices=STATUS_CHOICES, default=DRAFT)
    order_date      = models.DateField(help_text='Date du bon de commande')
    expected_date   = models.DateField(null=True, blank=True, help_text='Date de livraison prévue')
    delivery_date   = models.DateField(null=True, blank=True, help_text='Date de livraison réelle')

    # Finances
    tax_rate        = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal('18.00'))
    discount        = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    payment_method  = models.CharField(max_length=20, choices=PAYMENT_CHOICES,
                                       blank=True, default=BANK_TRANSFER)
    payment_terms   = models.CharField(max_length=100, blank=True,
                                       help_text='Ex: 30 jours net, paiement à la livraison')

    # Notes
    object_description = models.TextField(blank=True, help_text='Objet du bon de commande')
    notes           = models.TextField(blank=True)
    internal_notes  = models.TextField(blank=True, help_text='Notes internes (non imprimées)')

    # Traçabilité
    created_by      = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='purchase_orders_created',
    )
    approved_by     = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='purchase_orders_approved',
    )
    approved_at     = models.DateTimeField(null=True, blank=True)
    received_by     = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='purchase_orders_received',
    )
    received_at     = models.DateTimeField(null=True, blank=True)
    paid_at         = models.DateTimeField(null=True, blank=True)

    # Lien comptable
    accounting_entry_reception = models.ForeignKey(
        'AccountingEntry', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='purchase_orders_reception',
        help_text='Écriture comptable à la réception',
    )
    accounting_entry_payment = models.ForeignKey(
        'AccountingEntry', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='purchase_orders_payment',
        help_text='Écriture comptable au paiement',
    )

    # PDF généré
    pdf_file        = models.FileField(upload_to='purchase_orders/', null=True, blank=True)

    created_at      = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Bon de commande'
        verbose_name_plural = 'Bons de commande'
        ordering = ['-order_date', '-created_at']

    def __str__(self):
        return f"{self.reference} — {self.supplier.name}"

    def save(self, *args, **kwargs):
        if not self.reference:
            from datetime import date
            count = PurchaseOrder.objects.count() + 1
            self.reference = f"BC-{date.today().year}-{count:04d}"
        super().save(*args, **kwargs)

    # ── Calculs financiers ────────────────────────────────────────────────────
    @property
    def subtotal(self):
        return sum(line.total for line in self.lines.all())

    @property
    def tax_amount(self):
        return round(Decimal(str(self.subtotal)) * self.tax_rate / 100, 2)

    @property
    def total(self):
        return round(Decimal(str(self.subtotal)) + self.tax_amount - self.discount, 2)

    @property
    def total_ht(self):
        return round(Decimal(str(self.subtotal)) - self.discount, 2)

    # ── Statut comptable ──────────────────────────────────────────────────────
    @property
    def is_reception_posted(self):
        return self.accounting_entry_reception_id is not None

    @property
    def is_payment_posted(self):
        return self.accounting_entry_payment_id is not None

    @property
    def status_color(self):
        return {
            self.DRAFT:     'grey',
            self.APPROVED:  'blue',
            self.ORDERED:   'purple',
            self.RECEIVED:  'amber',
            self.INVOICED:  'orange',
            self.PAID:      'green',
            self.CANCELLED: 'red',
        }.get(self.status, 'grey')

    @property
    def status_icon(self):
        return {
            self.DRAFT:     '📝',
            self.APPROVED:  '✓',
            self.ORDERED:   '📦',
            self.RECEIVED:  '✅',
            self.INVOICED:  '🧾',
            self.PAID:      '💳',
            self.CANCELLED: '✕',
        }.get(self.status, '📝')


class PurchaseOrderLine(models.Model):
    """Ligne d'article d'un bon de commande."""

    id           = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.CASCADE, related_name='lines',
    )

    description  = models.CharField(max_length=300, help_text='Désignation de l\'article')
    reference    = models.CharField(max_length=100, blank=True, help_text='Référence article')
    quantity     = models.DecimalField(max_digits=10, decimal_places=3, default=Decimal('1.000'))
    unit         = models.CharField(max_length=20, blank=True, default='unité',
                                    help_text='Unité (unité, kg, litre, boîte...)')
    unit_price   = models.DecimalField(max_digits=12, decimal_places=2)

    # Compte de charge pour l'écriture comptable (6xx)
    account      = models.ForeignKey(
        'Account', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='purchase_order_lines',
        limit_choices_to={'number__startswith': '6'},
        help_text='Compte de charge OHADA (6xx)',
    )

    order        = models.PositiveIntegerField(default=0)
    notes        = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = 'Ligne de bon de commande'
        verbose_name_plural = 'Lignes de bon de commande'
        ordering = ['order', 'id']

    def __str__(self):
        return f"{self.description} × {self.quantity}"

    @property
    def total(self):
        return float(self.quantity) * float(self.unit_price)

    @property
    def total_decimal(self):
        return Decimal(str(self.quantity)) * Decimal(str(self.unit_price))
