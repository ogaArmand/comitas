from django import forms
from django.forms import inlineformset_factory, BaseInlineFormSet
from django.forms import modelformset_factory
from django.core.exceptions import ValidationError
from decimal import Decimal

from .models import (
    Journal,
    Account,
    ThirdParty,
    AccountingEntry,
    AccountingEntryLine,
)

from .models import (
    PayrollProfile,
    PayrollComponent,
    PayrollRun,
    PayrollRunEmployee,
)





class JournalForm(forms.ModelForm):
    class Meta:
        model = Journal
        fields = [
            "code",
            "name",
            "journal_type",
            "description",
            "sequence_prefix",
            "default_debit_account",
            "default_credit_account",
            "is_active",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
        }


class AccountForm(forms.ModelForm):
    class Meta:
        model = Account
        fields = [
            "number",
            "name",
            "account_type",
            "parent",
            "normal_balance",
            "allows_auxiliary",
            "allows_third_party",
            "is_reconcilable",
            "is_active",
        ]


class ThirdPartyForm(forms.ModelForm):
    class Meta:
        model = ThirdParty
        fields = [
            "third_party_type",
            "code",
            "name",
            "phone",
            "email",
            "address",
            "tax_identifier",
            "linked_user",
            "is_active",
        ]
        widgets = {
            "address": forms.Textarea(attrs={"rows": 3}),
        }


class AccountingEntryForm(forms.ModelForm):
    class Meta:
        model = AccountingEntry
        fields = [
            "journal",
            "period",
            "entry_date",
            "reference",
            "description",
        ]
        widgets = {
            "entry_date": forms.DateInput(attrs={"type": "date"}),
            "description": forms.TextInput(attrs={"placeholder": "Libellé de l'écriture"}),
            "reference": forms.TextInput(attrs={"placeholder": "Référence / pièce"}),
        }


class AccountingEntryLineForm(forms.ModelForm):
    class Meta:
        model = AccountingEntryLine
        fields = [
            "position",
            "account",
            "auxiliary_account",
            "third_party",
            "label",
            "debit",
            "credit",
        ]
        widgets = {
            "position": forms.NumberInput(attrs={"min": 1}),
            "label": forms.TextInput(attrs={"placeholder": "Libellé ligne"}),
            "debit": forms.NumberInput(attrs={"step": "0.01", "min": "0"}),
            "credit": forms.NumberInput(attrs={"step": "0.01", "min": "0"}),
        }


class BaseAccountingEntryLineFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()

        total_debit = Decimal("0.00")
        total_credit = Decimal("0.00")
        active_forms = 0

        for form in self.forms:
            if not hasattr(form, "cleaned_data"):
                continue

            if form.cleaned_data.get("DELETE", False):
                continue

            account = form.cleaned_data.get("account")
            debit = Decimal(form.cleaned_data.get("debit") or 0)
            credit = Decimal(form.cleaned_data.get("credit") or 0)

            if not account and debit == 0 and credit == 0:
                continue

            active_forms += 1

            if debit > 0 and credit > 0:
                raise ValidationError("Une ligne ne peut pas avoir à la fois un débit et un crédit.")

            if debit == 0 and credit == 0:
                raise ValidationError("Chaque ligne active doit avoir soit un débit, soit un crédit.")

            total_debit += debit
            total_credit += credit

        if active_forms < 2:
            raise ValidationError("Une écriture doit contenir au moins deux lignes.")

        if total_debit != total_credit:
            raise ValidationError(
                f"Écriture déséquilibrée : débit={total_debit} / crédit={total_credit}."
            )


AccountingEntryLineFormSet = inlineformset_factory(
    AccountingEntry,
    AccountingEntryLine,
    form=AccountingEntryLineForm,
    formset=BaseAccountingEntryLineFormSet,
    extra=4,
    can_delete=True,
)


class PayrollProfileForm(forms.ModelForm):
    class Meta:
        model = PayrollProfile
        fields = [
            "employee",
            "employee_code",
            "job_title",
            "salary_base",
            "payment_method",
            "third_party",
            "account_salary_expense",
            "account_salary_payable",
            "is_active",
        ]
        widgets = {
            "salary_base": forms.NumberInput(attrs={"step": "0.01", "min": "0"}),
        }


class PayrollComponentForm(forms.ModelForm):
    class Meta:
        model = PayrollComponent
        fields = [
            "code",
            "name",
            "component_type",
            "calculation_method",
            "amount",
            "rate",
            "account",
            "journal",
            "label",
            "is_active",
            "is_taxable",
            "is_social",
        ]
        widgets = {
            "amount": forms.NumberInput(attrs={"step": "0.01", "min": "0"}),
            "rate": forms.NumberInput(attrs={"step": "0.0001", "min": "0"}),
        }


class PayrollRunForm(forms.ModelForm):
    class Meta:
        model = PayrollRun
        fields = [
            "period",
            "month",
            "year",
            "journal",
            "description",
        ]
        widgets = {
            "month": forms.NumberInput(attrs={"min": 1, "max": 12}),
            "year": forms.NumberInput(attrs={"min": 2000}),
            "description": forms.TextInput(attrs={"placeholder": "Ex: Paie du mois d'avril 2026"}),
        }



class PayrollRunEmployeeSelectionForm(forms.ModelForm):
    class Meta:
        model = PayrollRunEmployee
        fields = ["is_selected", "approved_by_dg", "note"]
        widgets = {
            "note": forms.TextInput(attrs={"placeholder": "Observation"}),
        }

PayrollRunEmployeeSelectionFormSet = modelformset_factory(
    PayrollRunEmployee,
    form=PayrollRunEmployeeSelectionForm,
    extra=0,
)