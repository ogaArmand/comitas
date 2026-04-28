# apps/accounting/expense_accounting_service.py
"""
Service de comptabilisation automatique des dépenses — OHADA.

Schéma AVEC fournisseur (supplier renseigné) :
──────────────────────────────────────────────
  Écriture 1 — Journal Achat :
      Débit   6xx    Compte de charge (catégorie)   Montant
      Crédit  401    Fournisseurs                   Montant  ← ThirdParty lié

  Écriture 2 — Journal Trésorerie (si status = paid) :
      Débit   401    Fournisseurs                   Montant  ← même tiers
      Crédit  512/571 Trésorerie                   Montant

Schéma SANS fournisseur (paiement direct) :
───────────────────────────────────────────
  Écriture unique — Journal Achat :
      Débit   6xx    Compte de charge (catégorie)   Montant
      Crédit  512/571 Trésorerie                   Montant
"""

from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError

from .models import (
    AccountingEntry, AccountingEntryLine,
    Journal, Account, ThirdParty, AccountingPeriod,
)

PREFIX_FOURNISSEURS = "401"
PREFIX_BANK = "512"
PREFIX_CASH = "571"


def _get_account(prefix, label):
    acc = Account.objects.filter(number__startswith=prefix, is_active=True).order_by("number").first()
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
            f"Aucune période comptable ouverte pour le {entry_date}. "
            f"Ouvrez ou créez une période comptable."
        )
    return period


def _treasury_account(payment_method):
    if payment_method in ("cash", "mobile_money", "wave"):
        return _get_account(PREFIX_CASH, "Caisse (571)")
    return _get_account(PREFIX_BANK, "Banque (512)")


def _treasury_journal(acc_treasury):
    jtype = Journal.CASH if acc_treasury.number.startswith(PREFIX_CASH) else Journal.BANK
    jnl = Journal.objects.filter(journal_type=jtype, is_active=True).first()
    if not jnl:
        jnl = Journal.objects.filter(journal_type__in=[Journal.BANK, Journal.CASH], is_active=True).first()
    return jnl


@transaction.atomic
def generate_expense_accounting_entry(expense, user=None):
    """
    Génère les écritures comptables pour une dépense validée ou payée.
    Retourne l'écriture principale (e1), ou [e1, e2] si fournisseur + payée.
    """

    # ── Vérifications ─────────────────────────────────────────────────────────
    if expense.status not in [expense.VALIDATED, expense.PAID]:
        raise ValidationError("La dépense doit être validée ou payée avant comptabilisation.")

    if AccountingEntry.objects.filter(source_module="expense", source_id=str(expense.id)).exists():
        raise ValidationError(f"Dépense {expense.reference} déjà comptabilisée.")

    if not expense.category or not expense.category.account:
        cat = expense.category.name if expense.category else "—"
        raise ValidationError(
            f"La catégorie « {cat} » n'a pas de compte comptable. "
            f"Configurez-le dans Admin > Catégories de dépenses."
        )

    # ── Données ───────────────────────────────────────────────────────────────
    entry_date   = expense.expense_date
    period       = _get_period(entry_date)
    amount       = Decimal(str(expense.amount))
    acc_charge   = expense.category.account
    acc_fourn    = _get_account(PREFIX_FOURNISSEURS, "Fournisseurs (401)")
    acc_treasury = _treasury_account(expense.payment_method or "bank_transfer")
    journal_ac   = Journal.objects.filter(journal_type=Journal.PURCHASE, is_active=True).first()
    journal_tr   = _treasury_journal(acc_treasury)

    if not journal_ac:
        raise ValidationError("Aucun journal d'achat actif (type 'purchase').")

    pm_label = expense.get_payment_method_display() if hasattr(expense, "get_payment_method_display") else (expense.payment_method or "")
    label    = f"{expense.label} ({expense.reference})"

    # Fournisseur lié ?
    supplier = getattr(expense, "supplier", None)
    has_supplier = bool(supplier)

    entries = []

    # ══════════════════════════════════════════════════════════════════════════
    # ÉCRITURE 1 — Journal Achat : constatation de la charge
    # ══════════════════════════════════════════════════════════════════════════
    e1 = AccountingEntry.objects.create(
        journal=journal_ac, period=period, entry_date=entry_date,
        reference=expense.reference, description=label,
        status=AccountingEntry.POSTED,
        source_module="expense", source_id=str(expense.id),
        created_by=user, validated_by=user, validated_at=timezone.now(),
    )

    # Débit 6xx — Charge
    AccountingEntryLine.objects.create(
        entry=e1, position=1, account=acc_charge,
        label=label, debit=amount, credit=Decimal("0.00"),
    )

    if has_supplier:
        # Crédit 401 — Fournisseur identifié dans le grand livre tiers
        AccountingEntryLine.objects.create(
            entry=e1, position=2,
            account=acc_fourn,
            third_party=supplier,          # ← clé : lien ThirdParty
            label=f"Dette fournisseur — {supplier.name}",
            debit=Decimal("0.00"), credit=amount,
        )
    else:
        # Crédit direct trésorerie (pas de fournisseur)
        AccountingEntryLine.objects.create(
            entry=e1, position=2,
            account=acc_treasury,
            label=f"Règlement {pm_label} — {expense.reference}",
            debit=Decimal("0.00"), credit=amount,
        )

    entries.append(e1)

    # ══════════════════════════════════════════════════════════════════════════
    # ÉCRITURE 2 — Journal Trésorerie : règlement du fournisseur
    # Seulement si fournisseur lié ET dépense déjà payée
    # ══════════════════════════════════════════════════════════════════════════
    if has_supplier and expense.status == expense.PAID and journal_tr:
        pay_date = expense.paid_at.date() if expense.paid_at else entry_date

        e2 = AccountingEntry.objects.create(
            journal=journal_tr, period=period, entry_date=pay_date,
            reference=expense.reference,
            description=f"Règlement {supplier.name} — {expense.reference}",
            status=AccountingEntry.POSTED,
            source_module="expense_payment", source_id=str(expense.id),
            created_by=user, validated_by=user, validated_at=timezone.now(),
        )

        # Débit 401 — Apurement de la dette fournisseur
        AccountingEntryLine.objects.create(
            entry=e2, position=1,
            account=acc_fourn,
            third_party=supplier,          # ← même tiers
            label=f"Règlement {supplier.name} — {expense.reference}",
            debit=amount, credit=Decimal("0.00"),
        )

        # Crédit 512/571 — Trésorerie
        AccountingEntryLine.objects.create(
            entry=e2, position=2,
            account=acc_treasury,
            label=f"{pm_label} — {expense.reference}",
            debit=Decimal("0.00"), credit=amount,
        )

        entries.append(e2)

    return entries[0] if len(entries) == 1 else entries
