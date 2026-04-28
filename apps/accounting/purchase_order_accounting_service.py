# apps/accounting/purchase_order_accounting_service.py
"""
Service de comptabilisation des bons de commande — OHADA.

Écriture 1 — À la RÉCEPTION (marchandises/services reçus) :
─────────────────────────────────────────────────────────────
  Journal : Achat (AC)
  Débit   6xx   Compte de charge (par ligne)     Montant HT
  Crédit  401   Fournisseurs (tiers lié)          Montant HT total

Écriture 2 — Au PAIEMENT (règlement fournisseur) :
────────────────────────────────────────────────────
  Journal : Banque ou Caisse
  Débit   401   Fournisseurs (tiers lié)          Montant TTC
  Crédit  512/571  Trésorerie                     Montant TTC

Note : La TVA n'est pas dissociée ici (système simplifié Côte d'Ivoire).
Si votre régime fiscal exige la déductibilité TVA, ajoutez un compte 445.
"""

from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError

from .models import (
    AccountingEntry, AccountingEntryLine,
    Journal, Account, AccountingPeriod,
)

PREFIX_FOURNISSEURS = '401'
PREFIX_BANK         = '512'
PREFIX_CASH         = '571'
PREFIX_CHARGE       = '6'       # tout compte commençant par 6
PREFIX_CHARGE_DEFAUT = '601'    # Achats de marchandises (fallback)


def _get_account(prefix, label):
    acc = Account.objects.filter(
        number__startswith=prefix, is_active=True
    ).order_by('number').first()
    if not acc:
        raise ValidationError(
            f"Compte introuvable pour « {label} » (préfixe {prefix}). "
            f"Vérifiez votre plan comptable OHADA."
        )
    return acc


def _get_period(entry_date):
    period = AccountingPeriod.objects.filter(
        start_date__lte=entry_date,
        end_date__gte=entry_date,
        status=AccountingPeriod.OPEN,
        is_active=True,
    ).first()
    if not period:
        raise ValidationError(
            f"Aucune période comptable ouverte pour le {entry_date}."
        )
    return period


def _treasury_account(payment_method):
    if payment_method in ('cash', 'mobile_money', 'wave'):
        return _get_account(PREFIX_CASH, 'Caisse (571)')
    return _get_account(PREFIX_BANK, 'Banque (512)')


def _treasury_journal(acc_treasury):
    jtype = Journal.CASH if acc_treasury.number.startswith(PREFIX_CASH) else Journal.BANK
    jnl = Journal.objects.filter(journal_type=jtype, is_active=True).first()
    if not jnl:
        jnl = Journal.objects.filter(
            journal_type__in=[Journal.BANK, Journal.CASH], is_active=True
        ).first()
    return jnl


# ══════════════════════════════════════════════════════════════════════════════
# ÉCRITURE 1 — Réception (engagement de la charge)
# ══════════════════════════════════════════════════════════════════════════════

@transaction.atomic
def generate_reception_entry(purchase_order, user=None):
    """
    Génère l'écriture comptable à la réception du bon de commande.

    Pour chaque ligne :
        Débit  6xx  Compte de charge    Montant HT ligne
    Total :
        Crédit 401  Fournisseurs        Montant HT total
    """

    # ── Vérifications ─────────────────────────────────────────────────────────
    if purchase_order.status not in ['received', 'invoiced', 'paid']:
        raise ValidationError(
            "Le bon de commande doit être réceptionné avant comptabilisation."
        )

    if purchase_order.is_reception_posted:
        raise ValidationError(
            f"L'écriture de réception existe déjà : "
            f"{purchase_order.accounting_entry_reception.entry_number}"
        )

    if not purchase_order.lines.exists():
        raise ValidationError("Le bon de commande n'a aucune ligne.")

    entry_date = purchase_order.delivery_date or purchase_order.order_date
    period     = _get_period(entry_date)
    acc_fourn  = _get_account(PREFIX_FOURNISSEURS, 'Fournisseurs (401)')

    journal_ac = Journal.objects.filter(
        journal_type=Journal.PURCHASE, is_active=True
    ).first()
    if not journal_ac:
        raise ValidationError("Aucun journal d'achat actif (type 'purchase').")

    label_base = f"BC {purchase_order.reference} — {purchase_order.supplier.name}"

    entry = AccountingEntry.objects.create(
        journal      = journal_ac,
        period       = period,
        entry_date   = entry_date,
        reference    = purchase_order.reference,
        description  = f"Réception {label_base}",
        status       = AccountingEntry.POSTED,
        source_module= 'purchase_order_reception',
        source_id    = str(purchase_order.id),
        created_by   = user,
        validated_by = user,
        validated_at = timezone.now(),
    )

    total_ht = Decimal('0.00')

    # ── Une ligne de débit par ligne du bon de commande ───────────────────────
    for pos, line in enumerate(purchase_order.lines.all(), start=1):
        # Compte de charge : celui de la ligne, ou fallback 601
        if line.account:
            acc_charge = line.account
        else:
            acc_charge = _get_account(PREFIX_CHARGE_DEFAUT, 'Achats (601)')

        line_total = line.total_decimal.quantize(Decimal('0.01'))
        total_ht  += line_total

        AccountingEntryLine.objects.create(
            entry    = entry,
            position = pos,
            account  = acc_charge,
            label    = line.description,
            debit    = line_total,
            credit   = Decimal('0.00'),
        )

    # ── Une ligne de crédit 401 Fournisseurs ──────────────────────────────────
    AccountingEntryLine.objects.create(
        entry       = entry,
        position    = purchase_order.lines.count() + 1,
        account     = acc_fourn,
        third_party = purchase_order.supplier,   # ← tiers lié
        label       = f"Dette {purchase_order.supplier.name} — {purchase_order.reference}",
        debit       = Decimal('0.00'),
        credit      = total_ht,
    )

    # ── Sauvegarder le lien ───────────────────────────────────────────────────
    purchase_order.accounting_entry_reception = entry
    purchase_order.save(update_fields=['accounting_entry_reception', 'updated_at'])

    return entry


# ══════════════════════════════════════════════════════════════════════════════
# ÉCRITURE 2 — Paiement (règlement fournisseur)
# ══════════════════════════════════════════════════════════════════════════════

@transaction.atomic
def generate_payment_entry(purchase_order, user=None):
    """
    Génère l'écriture comptable au paiement du bon de commande.

        Débit  401     Fournisseurs      Montant TTC
        Crédit 512/571 Trésorerie        Montant TTC
    """

    # ── Vérifications ─────────────────────────────────────────────────────────
    if purchase_order.status != 'paid':
        raise ValidationError(
            "Le bon de commande doit être marqué 'payé' avant cette comptabilisation."
        )

    if purchase_order.is_payment_posted:
        raise ValidationError(
            f"L'écriture de paiement existe déjà : "
            f"{purchase_order.accounting_entry_payment.entry_number}"
        )

    if not purchase_order.is_reception_posted:
        raise ValidationError(
            "L'écriture de réception doit être générée en premier."
        )

    pay_date     = purchase_order.paid_at.date() if purchase_order.paid_at else timezone.now().date()
    period       = _get_period(pay_date)
    acc_fourn    = _get_account(PREFIX_FOURNISSEURS, 'Fournisseurs (401)')
    acc_treasury = _treasury_account(purchase_order.payment_method or 'bank_transfer')
    journal_tr   = _treasury_journal(acc_treasury)

    if not journal_tr:
        raise ValidationError("Aucun journal de trésorerie actif (banque/caisse).")

    ttc = purchase_order.total
    pm_label = purchase_order.get_payment_method_display() if hasattr(
        purchase_order, 'get_payment_method_display') else purchase_order.payment_method

    entry = AccountingEntry.objects.create(
        journal      = journal_tr,
        period       = period,
        entry_date   = pay_date,
        reference    = purchase_order.reference,
        description  = f"Règlement {purchase_order.supplier.name} — {purchase_order.reference}",
        status       = AccountingEntry.POSTED,
        source_module= 'purchase_order_payment',
        source_id    = str(purchase_order.id),
        created_by   = user,
        validated_by = user,
        validated_at = timezone.now(),
    )

    # Débit 401 — Apurement de la dette fournisseur
    AccountingEntryLine.objects.create(
        entry       = entry,
        position    = 1,
        account     = acc_fourn,
        third_party = purchase_order.supplier,   # ← même tiers
        label       = f"Règlement {purchase_order.supplier.name} — {purchase_order.reference}",
        debit       = Decimal(str(ttc)),
        credit      = Decimal('0.00'),
    )

    # Crédit 512/571 — Trésorerie
    AccountingEntryLine.objects.create(
        entry    = entry,
        position = 2,
        account  = acc_treasury,
        label    = f"{pm_label} — {purchase_order.reference}",
        debit    = Decimal('0.00'),
        credit   = Decimal(str(ttc)),
    )

    # ── Sauvegarder le lien ───────────────────────────────────────────────────
    purchase_order.accounting_entry_payment = entry
    purchase_order.save(update_fields=['accounting_entry_payment', 'updated_at'])

    return entry
