
import django
from apps.invoices.models import Invoice
from apps.accounting.models import Expense, AccountingEntry

print("=" * 60)
print("MIGRATION COMPTABLE — Factures payées existantes")
print("=" * 60)

from apps.accounting.invoice_accounting_service import generate_invoice_accounting_entry

invoices = Invoice.objects.filter(status='paid')
ok, errors = 0, []

for inv in invoices:
    already = AccountingEntry.objects.filter(
        source_module='invoice', source_id=str(inv.id)
    ).exists()
    if already:
        print(f'  SKIP {inv.reference} (déjà comptabilisée)')
        continue
    try:
        e1, e2 = generate_invoice_accounting_entry(inv, user=None)
        ok += 1
        print(f'  ✓ {inv.reference} → {e1.entry_number} + {e2.entry_number}')
    except Exception as e:
        errors.append((inv.reference, str(e)))
        print(f'  ✗ {inv.reference} → {e}')

print(f"\\nFactures : {ok} comptabilisées, {len(errors)} erreurs")

print("\\n" + "=" * 60)
print("MIGRATION COMPTABLE — Dépenses payées existantes")
print("=" * 60)

from apps.accounting.expense_accounting_service import generate_expense_accounting_entry

expenses = Expense.objects.filter(status='paid')
ok2, errors2 = 0, []

for exp in expenses:
    already = AccountingEntry.objects.filter(
        source_module='expense', source_id=str(exp.id)
    ).exists()
    if already:
        print(f'  SKIP {exp.reference} (déjà comptabilisée)')
        continue
    try:
        entry = generate_expense_accounting_entry(exp, user=None)
        ok2 += 1
        print(f'  ✓ {exp.reference} → {entry.entry_number}')
    except Exception as e:
        errors2.append((exp.reference, str(e)))
        print(f'  ✗ {exp.reference} → {e}')

print(f"\\nDépenses : {ok2} comptabilisées, {len(errors2)} erreurs")
print("\\nTerminé.")

