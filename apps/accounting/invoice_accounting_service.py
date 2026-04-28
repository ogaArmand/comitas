# apps/accounting/invoice_accounting_service.py
"""
Service de comptabilisation automatique des factures.

Schéma OHADA lors du paiement d'une facture patient :

Écriture 1 — Journal Vente (constatation créance) :
    Débit   411  Clients / Patients        TTC
    Crédit  701  Prestations médicales     HT
    Crédit  443  TVA collectée             TVA

Écriture 2 — Journal Banque/Caisse (encaissement) :
    Débit   512/571  Trésorerie            TTC
    Crédit  411      Clients / Patients    TTC
"""

from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError

from .models import (
    AccountingEntry, AccountingEntryLine,
    Journal, Account, ThirdParty, AccountingPeriod,
)

# ── Préfixes comptes OHADA ────────────────────────────────────────────────────
PREFIX_CLIENTS  = "411"
PREFIX_REVENUE  = "701"
PREFIX_TVA      = "443"
PREFIX_BANK     = "512"
PREFIX_CASH     = "571"


def _get_account(prefix, label):
    acc = Account.objects.filter(number__startswith=prefix, is_active=True).order_by("number").first()
    if not acc:
        raise ValidationError(
            f"Compte introuvable pour « {label} » (préfixe {prefix}). "
            f"Vérifiez votre plan comptable."
        )
    return acc


def _get_or_create_third_party(patient):
    ref  = getattr(patient, "reference", str(patient.pk)[:8])
    code = f"PAT-{ref}"
    tp, _ = ThirdParty.objects.get_or_create(
        code=code,
        defaults={
            "third_party_type": ThirdParty.CUSTOMER,
            "name":   getattr(patient, "full_name", str(patient)),
            "phone":  getattr(patient, "phone", ""),
            "linked_user": getattr(patient, "user", None),
        },
    )
    return tp


def _get_period(entry_date):
    period = AccountingPeriod.objects.filter(
        start_date__lte=entry_date,
        end_date__gte=entry_date,
        status=AccountingPeriod.OPEN,
        is_active=True,
    ).first()
    if not period:
        raise ValidationError(
            f"Aucune période comptable ouverte pour le {entry_date}. "
            f"Ouvrez une période comptable."
        )
    return period


def _treasury_account(payment_method):
    prefix = PREFIX_CASH if payment_method in ("cash", "mobile_money", "wave") else PREFIX_BANK
    label  = "Caisse (571)" if prefix == PREFIX_CASH else "Banque (512)"
    return _get_account(prefix, label)


@transaction.atomic
def generate_invoice_accounting_entry(invoice, user=None):
    """
    Génère 2 écritures comptables pour une facture payée :
    1. Constatation de la créance (Journal Vente)
    2. Encaissement (Journal Banque/Caisse)
    Retourne (entry_vente, entry_encaissement).
    """

    # ── Vérifications ─────────────────────────────────────────────────────────
    if invoice.status != "paid":
        raise ValidationError("La facture doit être 'payée' avant comptabilisation.")

    if AccountingEntry.objects.filter(source_module="invoice", source_id=str(invoice.id)).exists():
        raise ValidationError(f"Facture {invoice.reference} déjà comptabilisée.")

    entry_date  = invoice.paid_at.date() if invoice.paid_at else timezone.now().date()
    period      = _get_period(entry_date)

    # ── Montants ──────────────────────────────────────────────────────────────
    ht      = Decimal(str(invoice.subtotal))
    tva     = Decimal(str(invoice.tax_amount))
    ttc     = Decimal(str(invoice.total))
    remise  = Decimal(str(invoice.discount))
    ht_net  = ht - remise if remise > 0 else ht

    # ── Comptes ───────────────────────────────────────────────────────────────
    acc_client   = _get_account(PREFIX_CLIENTS, "Clients/Patients (411)")
    acc_revenue  = _get_account(PREFIX_REVENUE, "Prestations médicales (701)")
    acc_tva      = _get_account(PREFIX_TVA, "TVA collectée (443)") if tva > 0 else None
    acc_treasury = _treasury_account(invoice.payment_method or "bank_transfer")
    third_party  = _get_or_create_third_party(invoice.patient)

    # ── Journaux ──────────────────────────────────────────────────────────────
    jnl_vente = Journal.objects.filter(journal_type=Journal.SALE, is_active=True).first()
    if not jnl_vente:
        raise ValidationError("Aucun journal de vente actif (type 'sale').")

    treasury_type = Journal.CASH if acc_treasury.number.startswith(PREFIX_CASH) else Journal.BANK
    jnl_tres = (
        Journal.objects.filter(journal_type=treasury_type, is_active=True).first()
        or Journal.objects.filter(journal_type=Journal.BANK, is_active=True).first()
    )
    if not jnl_tres:
        raise ValidationError("Aucun journal de trésorerie actif (banque/caisse).")

    label = f"Facture {invoice.reference} – {invoice.patient.full_name}"

    # ════════════════════════════════════════════════════════════════════════
    # ÉCRITURE 1 — Constatation créance (Journal Vente)
    # ════════════════════════════════════════════════════════════════════════
    e1 = AccountingEntry.objects.create(
        journal=jnl_vente, period=period, entry_date=entry_date,
        reference=invoice.reference, description=label,
        status=AccountingEntry.POSTED,
        source_module="invoice", source_id=str(invoice.id),
        created_by=user, validated_by=user, validated_at=timezone.now(),
    )
    # Débit 411
    AccountingEntryLine.objects.create(
        entry=e1, position=1, account=acc_client,
        third_party=third_party, label=label,
        debit=ttc, credit=Decimal("0.00"),
    )
    # Crédit 701
    AccountingEntryLine.objects.create(
        entry=e1, position=2, account=acc_revenue, label=label,
        debit=Decimal("0.00"), credit=ht_net,
    )
    # Crédit 443 TVA (si applicable)
    if tva > 0 and acc_tva:
        AccountingEntryLine.objects.create(
            entry=e1, position=3, account=acc_tva,
            label=f"TVA {invoice.tax_rate}% – {invoice.reference}",
            debit=Decimal("0.00"), credit=tva,
        )

    # ════════════════════════════════════════════════════════════════════════
    # ÉCRITURE 2 — Encaissement (Journal Trésorerie)
    # ════════════════════════════════════════════════════════════════════════
    pm_label = invoice.get_payment_method_display() if hasattr(invoice, "get_payment_method_display") else (invoice.payment_method or "")
    e2 = AccountingEntry.objects.create(
        journal=jnl_tres, period=period, entry_date=entry_date,
        reference=invoice.reference,
        description=f"Encaissement {invoice.reference} – {pm_label}",
        status=AccountingEntry.POSTED,
        source_module="invoice_payment", source_id=str(invoice.id),
        created_by=user, validated_by=user, validated_at=timezone.now(),
    )
    # Débit 512/571
    AccountingEntryLine.objects.create(
        entry=e2, position=1, account=acc_treasury,
        label=f"Encaissement {invoice.reference} – {pm_label}",
        debit=ttc, credit=Decimal("0.00"),
    )
    # Crédit 411
    AccountingEntryLine.objects.create(
        entry=e2, position=2, account=acc_client,
        third_party=third_party,
        label=f"Solde facture {invoice.reference}",
        debit=Decimal("0.00"), credit=ttc,
    )

    return e1, e2
