from collections import defaultdict
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError

from .models import (
    PayrollRun,
    PayrollRunEmployee,
    Payslip,
    AccountingEntry,
    AccountingEntryLine,
    ThirdParty,
)

ZERO = Decimal("0.00")


def _get_employee_third_party(employee):
    return ThirdParty.objects.filter(
        linked_user=employee,
        third_party_type=ThirdParty.EMPLOYEE,
        is_active=True,
    ).first()


def _add_amount(bucket, account, side, amount, label="", third_party=None):
    amount = Decimal(amount or 0)
    if amount <= 0:
        return

    key = (
        str(account.id),
        str(third_party.id) if third_party else "",
        label or "",
    )

    if key not in bucket:
        bucket[key] = {
            "account": account,
            "debit": ZERO,
            "credit": ZERO,
            "label": label or "",
            "third_party": third_party,
        }

    bucket[key][side] += amount


@transaction.atomic
def generate_payroll_accounting_entry(payroll_run: PayrollRun, user=None):
    if payroll_run.status != PayrollRun.CALCULATED:
        raise ValidationError("La paie doit être calculée avant comptabilisation.")

    if payroll_run.payslips.filter(accounting_entry__isnull=False).exists():
        raise ValidationError("Cette paie a déjà été comptabilisée au moins une fois.")

    payslips = (
        payroll_run.payslips
        .select_related("employee", "payroll_profile", "third_party")
        .prefetch_related("lines", "lines__component")
    )

    if not payslips.exists():
        raise ValidationError("Aucun bulletin de salaire n'a été généré pour cette paie.")

    if not payroll_run.journal:
        raise ValidationError("Aucun journal de paie n'est configuré sur ce lancement.")

    if not payroll_run.period:
        raise ValidationError("Aucune période comptable n'est configurée sur ce lancement.")

    lines_bucket = {}
    total_debit = ZERO
    total_credit = ZERO

    for payslip in payslips:
        profile = payslip.payroll_profile
        if not profile:
            raise ValidationError(
                f"Le bulletin de {payslip.employee} n'a pas de profil de paie."
            )

        employee_third_party = payslip.third_party or _get_employee_third_party(payslip.employee)

        # 1) Salaire de base : débit charge salariale
        base_line = payslip.lines.filter(code="BASE").first()
        if base_line and base_line.amount > 0:
            base_expense_account = (
                profile.account_salary_expense
                or payroll_run.journal.default_debit_account
            )

            if not base_expense_account:
                raise ValidationError(
                    f"Aucun compte de charge salariale n'est configuré pour {payslip.employee}."
                )

            _add_amount(
                lines_bucket,
                account=base_expense_account,
                side="debit",
                amount=base_line.amount,
                label=f"Paie {payroll_run.month:02d}/{payroll_run.year} - salaire de base",
            )
            total_debit += Decimal(base_line.amount)

        # 2) Autres lignes de bulletin
        for line in payslip.lines.exclude(code="BASE"):
            if Decimal(line.amount or 0) <= 0:
                continue

            component = line.component
            if not component:
                continue

            if not component.account:
                raise ValidationError(
                    f"Le composant de paie '{component.name}' n'a pas de compte comptable."
                )

            if line.line_type in ["earning", "employer_charge"]:
                _add_amount(
                    lines_bucket,
                    account=component.account,
                    side="debit",
                    amount=line.amount,
                    label=f"Paie {payroll_run.month:02d}/{payroll_run.year} - {line.label}",
                )
                total_debit += Decimal(line.amount)
            else:
                third_party = employee_third_party if component.account.allows_third_party else None
                _add_amount(
                    lines_bucket,
                    account=component.account,
                    side="credit",
                    amount=line.amount,
                    label=f"Paie {payroll_run.month:02d}/{payroll_run.year} - {line.label}",
                    third_party=third_party,
                )
                total_credit += Decimal(line.amount)

        # 3) Net à payer : crédit du compte salarié
        payable_account = (
            profile.account_salary_payable
            or payroll_run.journal.default_credit_account
        )

        if not payable_account:
            raise ValidationError(
                f"Aucun compte de salaire à payer n'est configuré pour {payslip.employee}."
            )

        third_party = employee_third_party if payable_account.allows_third_party else None

        _add_amount(
            lines_bucket,
            account=payable_account,
            side="credit",
            amount=payslip.net_salary,
            label=f"Paie {payroll_run.month:02d}/{payroll_run.year} - net à payer",
            third_party=third_party,
        )
        total_credit += Decimal(payslip.net_salary)

    if total_debit != total_credit:
        raise ValidationError(
            f"Écriture déséquilibrée : débit={total_debit} / crédit={total_credit}."
        )

    entry = AccountingEntry.objects.create(
        journal=payroll_run.journal,
        period=payroll_run.period,
        entry_date=payroll_run.period.end_date,
        description=f"Comptabilisation paie {payroll_run.month:02d}/{payroll_run.year}",
        status=AccountingEntry.POSTED,
        source_module="payroll",
        source_id=str(payroll_run.id),
        created_by=user,
        validated_by=user,
        validated_at=timezone.now(),
    )

    position = 1
    for item in lines_bucket.values():
        AccountingEntryLine.objects.create(
            entry=entry,
            position=position,
            account=item["account"],
            third_party=item["third_party"],
            label=item["label"] or "Paie",
            debit=item["debit"],
            credit=item["credit"],
        )
        position += 1

    payslips.update(accounting_entry=entry)
    payroll_run.status = PayrollRun.POSTED
    payroll_run.validated_by = user
    payroll_run.validated_at = timezone.now()
    payroll_run.save(update_fields=["status", "validated_by", "validated_at", "updated_at"])

    return entry