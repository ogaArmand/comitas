from decimal import Decimal

from django.db.models import Sum, F, Value, DecimalField
from django.db.models.functions import Coalesce

from .models import AccountingEntry, AccountingEntryLine


DECIMAL_ZERO = Decimal("0.00")


def get_posted_lines_queryset(
    period_id=None,
    date_from=None,
    date_to=None,
    account_id=None,
    third_party_id=None,
):
    qs = (
        AccountingEntryLine.objects
        .select_related(
            "entry",
            "entry__journal",
            "entry__period",
            "account",
            "auxiliary_account",
            "third_party",
        )
        .filter(entry__status=AccountingEntry.POSTED)
    )

    if period_id:
        qs = qs.filter(entry__period_id=period_id)

    if date_from:
        qs = qs.filter(entry__entry_date__gte=date_from)

    if date_to:
        qs = qs.filter(entry__entry_date__lte=date_to)

    if account_id:
        qs = qs.filter(account_id=account_id)

    if third_party_id:
        qs = qs.filter(third_party_id=third_party_id)

    return qs


def build_balance_report(period_id=None, date_from=None, date_to=None):
    qs = get_posted_lines_queryset(
        period_id=period_id,
        date_from=date_from,
        date_to=date_to,
    )

    grouped = (
        qs.values(
            "account_id",
            "account__number",
            "account__name",
            "account__account_type",
            "account__normal_balance",
        )
        .annotate(
            total_debit=Coalesce(Sum("debit"), Value(DECIMAL_ZERO), output_field=DecimalField(max_digits=18, decimal_places=2)),
            total_credit=Coalesce(Sum("credit"), Value(DECIMAL_ZERO), output_field=DecimalField(max_digits=18, decimal_places=2)),
        )
        .order_by("account__number")
    )

    rows = []
    grand_total_debit = DECIMAL_ZERO
    grand_total_credit = DECIMAL_ZERO

    for item in grouped:
        total_debit = item["total_debit"] or DECIMAL_ZERO
        total_credit = item["total_credit"] or DECIMAL_ZERO
        balance = total_debit - total_credit

        if balance >= 0:
            balance_debit = balance
            balance_credit = DECIMAL_ZERO
        else:
            balance_debit = DECIMAL_ZERO
            balance_credit = abs(balance)

        rows.append({
            "account_id": item["account_id"],
            "account_number": item["account__number"],
            "account_name": item["account__name"],
            "account_type": item["account__account_type"],
            "normal_balance": item["account__normal_balance"],
            "total_debit": total_debit,
            "total_credit": total_credit,
            "balance_debit": balance_debit,
            "balance_credit": balance_credit,
            "net_balance": balance,
        })

        grand_total_debit += total_debit
        grand_total_credit += total_credit

    return {
        "rows": rows,
        "summary": {
            "total_debit": grand_total_debit,
            "total_credit": grand_total_credit,
            "is_balanced": grand_total_debit == grand_total_credit,
        }
    }


def build_general_ledger(period_id=None, date_from=None, date_to=None, account_id=None):
    qs = get_posted_lines_queryset(
        period_id=period_id,
        date_from=date_from,
        date_to=date_to,
        account_id=account_id,
    ).order_by("account__number", "entry__entry_date", "entry__entry_number", "position", "id")

    accounts = {}
    for line in qs:
        acc_id = str(line.account_id)
        if acc_id not in accounts:
            accounts[acc_id] = {
                "account_id": line.account_id,
                "account_number": line.account.number,
                "account_name": line.account.name,
                "account_type": line.account.account_type,
                "normal_balance": line.account.normal_balance,
                "entries": [],
                "total_debit": DECIMAL_ZERO,
                "total_credit": DECIMAL_ZERO,
                "net_balance": DECIMAL_ZERO,
            }

        item = accounts[acc_id]
        running_balance = item["net_balance"] + (line.debit - line.credit)
        item["entries"].append({
            "entry_id": line.entry_id,
            "entry_number": line.entry.entry_number,
            "entry_date": line.entry.entry_date,
            "journal_code": line.entry.journal.code,
            "journal_name": line.entry.journal.name,
            "reference": line.entry.reference,
            "description": line.entry.description,
            "line_label": line.label,
            "third_party_id": line.third_party_id,
            "third_party_code": line.third_party.code if line.third_party else None,
            "third_party_name": line.third_party.name if line.third_party else None,
            "auxiliary_account_id": line.auxiliary_account_id,
            "auxiliary_account_code": line.auxiliary_account.code if line.auxiliary_account else None,
            "auxiliary_account_name": line.auxiliary_account.name if line.auxiliary_account else None,
            "debit": line.debit,
            "credit": line.credit,
            "running_balance": running_balance,
        })
        item["total_debit"] += line.debit
        item["total_credit"] += line.credit
        item["net_balance"] = running_balance

    return {
        "accounts": list(accounts.values())
    }


def build_third_party_balance(period_id=None, date_from=None, date_to=None, third_party_id=None):
    qs = get_posted_lines_queryset(
        period_id=period_id,
        date_from=date_from,
        date_to=date_to,
        third_party_id=third_party_id,
    ).filter(third_party__isnull=False)

    grouped = (
        qs.values(
            "third_party_id",
            "third_party__code",
            "third_party__name",
            "third_party__third_party_type",
            "account_id",
            "account__number",
            "account__name",
        )
        .annotate(
            total_debit=Coalesce(Sum("debit"), Value(DECIMAL_ZERO), output_field=DecimalField(max_digits=18, decimal_places=2)),
            total_credit=Coalesce(Sum("credit"), Value(DECIMAL_ZERO), output_field=DecimalField(max_digits=18, decimal_places=2)),
        )
        .order_by("third_party__name", "account__number")
    )

    rows = []
    for item in grouped:
        total_debit = item["total_debit"] or DECIMAL_ZERO
        total_credit = item["total_credit"] or DECIMAL_ZERO
        net_balance = total_debit - total_credit

        rows.append({
            "third_party_id": item["third_party_id"],
            "third_party_code": item["third_party__code"],
            "third_party_name": item["third_party__name"],
            "third_party_type": item["third_party__third_party_type"],
            "account_id": item["account_id"],
            "account_number": item["account__number"],
            "account_name": item["account__name"],
            "total_debit": total_debit,
            "total_credit": total_credit,
            "net_balance": net_balance,
        })

    return {"rows": rows}


def build_third_party_ledger(period_id=None, date_from=None, date_to=None, third_party_id=None):
    qs = get_posted_lines_queryset(
        period_id=period_id,
        date_from=date_from,
        date_to=date_to,
        third_party_id=third_party_id,
    ).filter(third_party__isnull=False).order_by(
        "third_party__name",
        "account__number",
        "entry__entry_date",
        "entry__entry_number",
        "position",
        "id",
    )

    groups = {}
    for line in qs:
        key = f"{line.third_party_id}::{line.account_id}"
        if key not in groups:
            groups[key] = {
                "third_party_id": line.third_party_id,
                "third_party_code": line.third_party.code,
                "third_party_name": line.third_party.name,
                "third_party_type": line.third_party.third_party_type,
                "account_id": line.account_id,
                "account_number": line.account.number,
                "account_name": line.account.name,
                "entries": [],
                "total_debit": DECIMAL_ZERO,
                "total_credit": DECIMAL_ZERO,
                "net_balance": DECIMAL_ZERO,
            }

        item = groups[key]
        running_balance = item["net_balance"] + (line.debit - line.credit)
        item["entries"].append({
            "entry_id": line.entry_id,
            "entry_number": line.entry.entry_number,
            "entry_date": line.entry.entry_date,
            "journal_code": line.entry.journal.code,
            "journal_name": line.entry.journal.name,
            "reference": line.entry.reference,
            "description": line.entry.description,
            "line_label": line.label,
            "debit": line.debit,
            "credit": line.credit,
            "running_balance": running_balance,
            "auxiliary_account_id": line.auxiliary_account_id,
            "auxiliary_account_code": line.auxiliary_account.code if line.auxiliary_account else None,
            "auxiliary_account_name": line.auxiliary_account.name if line.auxiliary_account else None,
        })
        item["total_debit"] += line.debit
        item["total_credit"] += line.credit
        item["net_balance"] = running_balance

    return {
        "third_parties": list(groups.values())
    }