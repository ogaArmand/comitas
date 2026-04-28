from decimal import Decimal

from django.db.models import Sum, F, DecimalField, ExpressionWrapper
from django.db.models.functions import Coalesce

from .models import (
    AccountingEntryLine,
    AccountingEntry,
    AccountingPeriod,
    FiscalYear,
    Account,
)

ZERO = Decimal("0.00")


def _signed_balance(account_type, normal_balance, debit, credit):
    debit = debit or ZERO
    credit = credit or ZERO

    if normal_balance == Account.DEBIT:
        return debit - credit
    return credit - debit


def _base_queryset(period=None, fiscal_year=None):
    qs = AccountingEntryLine.objects.select_related(
        "entry",
        "entry__period",
        "account",
    ).filter(
        entry__status=AccountingEntry.POSTED,
    )

    if period:
        qs = qs.filter(entry__period=period)
    elif fiscal_year:
        qs = qs.filter(entry__period__fiscal_year=fiscal_year)

    return qs


def _group_lines(qs):
    return (
        qs.values(
            "account_id",
            "account__number",
            "account__name",
            "account__account_type",
            "account__normal_balance",
        )
        .annotate(
            total_debit=Coalesce(Sum("debit"), ZERO),
            total_credit=Coalesce(Sum("credit"), ZERO),
        )
        .order_by("account__number")
    )


def build_income_statement(period=None, fiscal_year=None):
    qs = _base_queryset(period=period, fiscal_year=fiscal_year)
    grouped = _group_lines(qs)

    revenues = []
    expenses = []

    total_revenue = ZERO
    total_expense = ZERO

    for row in grouped:
        account_type = row["account__account_type"]
        normal_balance = row["account__normal_balance"]
        balance = _signed_balance(
            account_type=account_type,
            normal_balance=normal_balance,
            debit=row["total_debit"],
            credit=row["total_credit"],
        )

        account_data = {
            "account_id": row["account_id"],
            "number": row["account__number"],
            "name": row["account__name"],
            "debit": row["total_debit"],
            "credit": row["total_credit"],
            "balance": balance,
        }

        if account_type == Account.REVENUE:
            revenues.append(account_data)
            total_revenue += balance

        elif account_type == Account.EXPENSE:
            expenses.append(account_data)
            total_expense += balance

        elif account_type in [Account.PAYROLL, Account.TAX] and normal_balance == Account.DEBIT:
            expenses.append(account_data)
            total_expense += balance

    net_result = total_revenue - total_expense

    return {
        "revenues": revenues,
        "expenses": expenses,
        "total_revenue": total_revenue,
        "total_expense": total_expense,
        "net_result": net_result,
    }


def build_balance_sheet(period=None, fiscal_year=None):
    qs = _base_queryset(period=period, fiscal_year=fiscal_year)
    grouped = _group_lines(qs)

    assets = []
    liabilities = []
    equity = []

    total_assets = ZERO
    total_liabilities = ZERO
    total_equity = ZERO

    for row in grouped:
        account_type = row["account__account_type"]
        normal_balance = row["account__normal_balance"]
        balance = _signed_balance(
            account_type=account_type,
            normal_balance=normal_balance,
            debit=row["total_debit"],
            credit=row["total_credit"],
        )

        if balance == ZERO:
            continue

        account_data = {
            "account_id": row["account_id"],
            "number": row["account__number"],
            "name": row["account__name"],
            "debit": row["total_debit"],
            "credit": row["total_credit"],
            "balance": balance,
        }

        if account_type in [Account.ASSET, Account.TREASURY]:
            assets.append(account_data)
            total_assets += balance

        elif account_type == Account.LIABILITY:
            liabilities.append(account_data)
            total_liabilities += balance

        elif account_type == Account.EQUITY:
            equity.append(account_data)
            total_equity += balance

        elif account_type in [Account.THIRD_PARTY, Account.PAYROLL, Account.TAX]:
            if normal_balance == Account.DEBIT:
                assets.append(account_data)
                total_assets += balance
            else:
                liabilities.append(account_data)
                total_liabilities += balance

    income_statement = build_income_statement(period=period, fiscal_year=fiscal_year)
    net_result = income_statement["net_result"]

    if net_result != ZERO:
        result_line = {
            "account_id": None,
            "number": "",
            "name": "Résultat de l'exercice",
            "debit": ZERO,
            "credit": ZERO,
            "balance": net_result,
        }
        equity.append(result_line)
        total_equity += net_result

    total_passif = total_liabilities + total_equity

    return {
        "assets": assets,
        "liabilities": liabilities,
        "equity": equity,
        "total_assets": total_assets,
        "total_liabilities": total_liabilities,
        "total_equity": total_equity,
        "total_passif": total_passif,
        "net_result": net_result,
        "is_balanced": total_assets == total_passif,
    }


def build_financial_dashboard(period=None, fiscal_year=None):
    qs = _base_queryset(period=period, fiscal_year=fiscal_year)
    grouped = _group_lines(qs)

    revenue = ZERO
    expense = ZERO
    treasury = ZERO
    receivables = ZERO
    payables = ZERO

    revenue_lines = []
    expense_lines = []
    treasury_lines = []
    receivable_lines = []
    payable_lines = []

    for row in grouped:
        account_type = row["account__account_type"]
        normal_balance = row["account__normal_balance"]

        balance = _signed_balance(
            account_type=account_type,
            normal_balance=normal_balance,
            debit=row["total_debit"],
            credit=row["total_credit"],
        )

        if balance == ZERO:
            continue

        line = {
            "account_id": row["account_id"],
            "number": row["account__number"],
            "name": row["account__name"],
            "debit": row["total_debit"],
            "credit": row["total_credit"],
            "balance": balance,
        }

        if account_type == Account.REVENUE:
            revenue += balance
            revenue_lines.append(line)

        elif account_type == Account.EXPENSE:
            expense += balance
            expense_lines.append(line)

        elif account_type in [Account.PAYROLL, Account.TAX] and normal_balance == Account.DEBIT:
            expense += balance
            expense_lines.append(line)

        elif account_type == Account.TREASURY:
            treasury += balance
            treasury_lines.append(line)

        elif account_type == Account.THIRD_PARTY:
            if normal_balance == Account.DEBIT:
                receivables += balance
                receivable_lines.append(line)
            else:
                payables += balance
                payable_lines.append(line)

        elif account_type == Account.PAYROLL and normal_balance == Account.CREDIT:
            payables += balance
            payable_lines.append(line)

        elif account_type == Account.TAX and normal_balance == Account.CREDIT:
            payables += balance
            payable_lines.append(line)

    net_result = revenue - expense

    return {
        "revenue": revenue,
        "expense": expense,
        "net_result": net_result,
        "treasury": treasury,
        "receivables": receivables,
        "payables": payables,
        "revenue_lines": revenue_lines[:5],
        "expense_lines": expense_lines[:5],
        "treasury_lines": treasury_lines[:5],
        "receivable_lines": receivable_lines[:5],
        "payable_lines": payable_lines[:5],
    }