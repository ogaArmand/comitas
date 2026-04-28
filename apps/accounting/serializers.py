from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import serializers

from .models import (
    FiscalYear,
    AccountingPeriod,
    Journal,
    Account,
    ThirdParty,
    AuxiliaryAccount,
    JournalAccountConfig,
    AccountingEntry,
    AccountingEntryLine,
    ExpenseCategory,
    Expense,
    SalaryPayment,
)


from .models import (
    PayrollProfile,
    PayrollComponent,
    PayrollRun,
    Payslip,
    PayslipLine,
)
from .payroll_services import generate_payroll_run_payslips

User = get_user_model()


# =========================================================
# OUTILS
# =========================================================

class UserMiniSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("id", "username", "full_name")

    def get_full_name(self, obj):
        if hasattr(obj, "get_full_name"):
            full_name = obj.get_full_name()
            if full_name:
                return full_name
        first_name = getattr(obj, "first_name", "") or ""
        last_name = getattr(obj, "last_name", "") or ""
        full_name = f"{first_name} {last_name}".strip()
        return full_name or getattr(obj, "username", "")


# =========================================================
# EXERCICES ET PÉRIODES
# =========================================================

class FiscalYearSerializer(serializers.ModelSerializer):
    class Meta:
        model = FiscalYear
        fields = (
            "id",
            "code",
            "name",
            "start_date",
            "end_date",
            "status",
            "is_active",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        start_date = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end_date = attrs.get("end_date", getattr(self.instance, "end_date", None))

        if start_date and end_date and start_date >= end_date:
            raise serializers.ValidationError({
                "end_date": "La date de fin doit être postérieure à la date de début."
            })

        return attrs


class AccountingPeriodSerializer(serializers.ModelSerializer):
    fiscal_year_detail = FiscalYearSerializer(source="fiscal_year", read_only=True)

    class Meta:
        model = AccountingPeriod
        fields = (
            "id",
            "fiscal_year",
            "fiscal_year_detail",
            "code",
            "name",
            "start_date",
            "end_date",
            "month",
            "year",
            "status",
            "is_active",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        fiscal_year = attrs.get("fiscal_year", getattr(self.instance, "fiscal_year", None))
        start_date = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end_date = attrs.get("end_date", getattr(self.instance, "end_date", None))

        if start_date and end_date and start_date >= end_date:
            raise serializers.ValidationError({
                "end_date": "La date de fin doit être postérieure à la date de début."
            })

        if fiscal_year and start_date and end_date:
            if start_date < fiscal_year.start_date or end_date > fiscal_year.end_date:
                raise serializers.ValidationError(
                    "La période comptable doit être comprise dans l'exercice comptable."
                )

        return attrs


# =========================================================
# PLAN COMPTABLE / TIERS / AUXILIAIRES
# =========================================================

class AccountMiniSerializer(serializers.ModelSerializer):
    class Meta:
        model = Account
        fields = (
            "id",
            "number",
            "name",
            "account_type",
            "normal_balance",
            "allows_auxiliary",
            "allows_third_party",
            "is_reconcilable",
            "is_active",
        )


class ThirdPartySerializer(serializers.ModelSerializer):
    linked_user_detail = UserMiniSerializer(source="linked_user", read_only=True)

    class Meta:
        model = ThirdParty
        fields = (
            "id",
            "third_party_type",
            "code",
            "name",
            "phone",
            "email",
            "address",
            "tax_identifier",
            "linked_user",
            "linked_user_detail",
            "is_active",
            "created_at",
            "updated_at",
        )


class AuxiliaryAccountSerializer(serializers.ModelSerializer):
    account_detail = AccountMiniSerializer(source="account", read_only=True)
    third_party_detail = ThirdPartySerializer(source="third_party", read_only=True)

    class Meta:
        model = AuxiliaryAccount
        fields = (
            "id",
            "account",
            "account_detail",
            "code",
            "name",
            "third_party",
            "third_party_detail",
            "is_active",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        account = attrs.get("account", getattr(self.instance, "account", None))
        third_party = attrs.get("third_party", getattr(self.instance, "third_party", None))

        if account and not account.allows_auxiliary:
            raise serializers.ValidationError({
                "account": "Ce compte n'autorise pas les comptes auxiliaires."
            })

        if third_party and account and not account.allows_third_party:
            # Ce n'est pas forcément obligatoire dans toutes les comptabilités,
            # mais ici on reste cohérent avec ton modèle.
            raise serializers.ValidationError({
                "third_party": "Ce compte n'autorise pas l'association à un tiers."
            })

        return attrs


class AccountSerializer(serializers.ModelSerializer):
    parent_detail = AccountMiniSerializer(source="parent", read_only=True)
    auxiliary_accounts = AuxiliaryAccountSerializer(many=True, read_only=True)

    class Meta:
        model = Account
        fields = (
            "id",
            "number",
            "name",
            "account_type",
            "parent",
            "parent_detail",
            "normal_balance",
            "allows_auxiliary",
            "allows_third_party",
            "is_reconcilable",
            "is_active",
            "auxiliary_accounts",
            "created_at",
            "updated_at",
        )


# =========================================================
# JOURNAUX
# =========================================================

class JournalSerializer(serializers.ModelSerializer):
    default_debit_account_detail = AccountMiniSerializer(source="default_debit_account", read_only=True)
    default_credit_account_detail = AccountMiniSerializer(source="default_credit_account", read_only=True)

    class Meta:
        model = Journal
        fields = (
            "id",
            "code",
            "name",
            "journal_type",
            "description",
            "sequence_prefix",
            "next_sequence",
            "default_debit_account",
            "default_debit_account_detail",
            "default_credit_account",
            "default_credit_account_detail",
            "is_active",
            "created_at",
            "updated_at",
        )


class JournalAccountConfigSerializer(serializers.ModelSerializer):
    journal_detail = JournalSerializer(source="journal", read_only=True)
    account_detail = AccountMiniSerializer(source="account", read_only=True)
    auxiliary_account_detail = AuxiliaryAccountSerializer(source="auxiliary_account", read_only=True)

    class Meta:
        model = JournalAccountConfig
        fields = (
            "id",
            "journal",
            "journal_detail",
            "account",
            "account_detail",
            "auxiliary_account",
            "auxiliary_account_detail",
            "label",
            "movement_side",
            "is_default",
            "is_active",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        account = attrs.get("account", getattr(self.instance, "account", None))
        auxiliary_account = attrs.get("auxiliary_account", getattr(self.instance, "auxiliary_account", None))

        if auxiliary_account and account and auxiliary_account.account_id != account.id:
            raise serializers.ValidationError({
                "auxiliary_account": "Le compte auxiliaire ne correspond pas au compte principal."
            })

        return attrs


# =========================================================
# ÉCRITURES COMPTABLES
# =========================================================

class AccountingEntryLineSerializer(serializers.ModelSerializer):
    account_detail = AccountMiniSerializer(source="account", read_only=True)
    auxiliary_account_detail = AuxiliaryAccountSerializer(source="auxiliary_account", read_only=True)
    third_party_detail = ThirdPartySerializer(source="third_party", read_only=True)

    class Meta:
        model = AccountingEntryLine
        fields = (
            "id",
            "position",
            "account",
            "account_detail",
            "auxiliary_account",
            "auxiliary_account_detail",
            "third_party",
            "third_party_detail",
            "label",
            "debit",
            "credit",
        )

    def validate(self, attrs):
        account = attrs.get("account", getattr(self.instance, "account", None))
        auxiliary_account = attrs.get("auxiliary_account", getattr(self.instance, "auxiliary_account", None))
        third_party = attrs.get("third_party", getattr(self.instance, "third_party", None))
        debit = attrs.get("debit", getattr(self.instance, "debit", Decimal("0.00")))
        credit = attrs.get("credit", getattr(self.instance, "credit", Decimal("0.00")))

        debit = Decimal(debit or 0)
        credit = Decimal(credit or 0)

        if debit < 0 or credit < 0:
            raise serializers.ValidationError("Le débit et le crédit doivent être positifs.")

        if debit > 0 and credit > 0:
            raise serializers.ValidationError("Une ligne ne peut pas avoir à la fois un débit et un crédit.")

        if debit == 0 and credit == 0:
            raise serializers.ValidationError("Une ligne doit avoir soit un débit, soit un crédit.")

        if auxiliary_account:
            if not account:
                raise serializers.ValidationError({
                    "account": "Le compte principal est obligatoire lorsque le compte auxiliaire est renseigné."
                })
            if auxiliary_account.account_id != account.id:
                raise serializers.ValidationError({
                    "auxiliary_account": "Le compte auxiliaire ne correspond pas au compte principal."
                })
            if not account.allows_auxiliary:
                raise serializers.ValidationError({
                    "auxiliary_account": "Ce compte n'autorise pas de compte auxiliaire."
                })

        if third_party and account and not account.allows_third_party:
            raise serializers.ValidationError({
                "third_party": "Ce compte n'autorise pas l'utilisation d'un tiers."
            })

        return attrs


class AccountingEntryListSerializer(serializers.ModelSerializer):
    journal_detail = JournalSerializer(source="journal", read_only=True)
    period_detail = AccountingPeriodSerializer(source="period", read_only=True)
    created_by_detail = UserMiniSerializer(source="created_by", read_only=True)
    validated_by_detail = UserMiniSerializer(source="validated_by", read_only=True)
    total_debit = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    total_credit = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    is_balanced = serializers.BooleanField(read_only=True)
    lines_count = serializers.SerializerMethodField()

    class Meta:
        model = AccountingEntry
        fields = (
            "id",
            "journal",
            "journal_detail",
            "period",
            "period_detail",
            "entry_number",
            "entry_date",
            "reference",
            "description",
            "status",
            "source_module",
            "source_id",
            "created_by",
            "created_by_detail",
            "validated_by",
            "validated_by_detail",
            "validated_at",
            "total_debit",
            "total_credit",
            "is_balanced",
            "lines_count",
            "created_at",
            "updated_at",
        )

    def get_lines_count(self, obj):
        return obj.lines.count()


class AccountingEntryDetailSerializer(serializers.ModelSerializer):
    journal_detail = JournalSerializer(source="journal", read_only=True)
    period_detail = AccountingPeriodSerializer(source="period", read_only=True)
    created_by_detail = UserMiniSerializer(source="created_by", read_only=True)
    validated_by_detail = UserMiniSerializer(source="validated_by", read_only=True)
    lines = AccountingEntryLineSerializer(many=True)
    total_debit = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    total_credit = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    is_balanced = serializers.BooleanField(read_only=True)

    class Meta:
        model = AccountingEntry
        fields = (
            "id",
            "journal",
            "journal_detail",
            "period",
            "period_detail",
            "entry_number",
            "entry_date",
            "reference",
            "description",
            "status",
            "source_module",
            "source_id",
            "created_by",
            "created_by_detail",
            "validated_by",
            "validated_by_detail",
            "validated_at",
            "lines",
            "total_debit",
            "total_credit",
            "is_balanced",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "entry_number",
            "created_by",
            "validated_by",
            "validated_at",
            "total_debit",
            "total_credit",
            "is_balanced",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        instance = getattr(self, "instance", None)
        period = attrs.get("period", getattr(instance, "period", None))
        entry_date = attrs.get("entry_date", getattr(instance, "entry_date", None))
        status = attrs.get("status", getattr(instance, "status", AccountingEntry.DRAFT))

        if instance and instance.status == AccountingEntry.POSTED:
            raise serializers.ValidationError(
                "Une écriture validée ne peut pas être modifiée directement."
            )

        if instance and instance.status == AccountingEntry.CANCELLED:
            raise serializers.ValidationError(
                "Une écriture annulée ne peut pas être modifiée."
            )

        if period:
            if period.status == AccountingPeriod.CLOSED:
                raise serializers.ValidationError({
                    "period": "Impossible d'enregistrer une écriture dans une période clôturée."
                })
            if entry_date and (entry_date < period.start_date or entry_date > period.end_date):
                raise serializers.ValidationError({
                    "entry_date": "La date de l'écriture doit appartenir à la période sélectionnée."
                })

        if status == AccountingEntry.POSTED:
            # On interdit de poster directement par le CRUD standard.
            # La validation doit passer par un endpoint/action dédiée.
            raise serializers.ValidationError({
                "status": "Utilisez l'action de validation pour poster une écriture."
            })

        return attrs

    def validate_lines(self, lines):
        if not lines or len(lines) < 2:
            raise serializers.ValidationError("Une écriture doit contenir au moins deux lignes.")

        total_debit = Decimal("0.00")
        total_credit = Decimal("0.00")

        for line in lines:
            debit = Decimal(line.get("debit") or 0)
            credit = Decimal(line.get("credit") or 0)
            total_debit += debit
            total_credit += credit

        if total_debit != total_credit:
            raise serializers.ValidationError(
                f"Écriture déséquilibrée : débit={total_debit} / crédit={total_credit}."
            )

        return lines

    @transaction.atomic
    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        self.validate_lines(lines_data)

        request = self.context.get("request")
        if request and request.user and request.user.is_authenticated:
            validated_data["created_by"] = request.user

        entry = AccountingEntry.objects.create(**validated_data)

        lines_to_create = []
        for index, line_data in enumerate(lines_data, start=1):
            line_data.setdefault("position", index)
            lines_to_create.append(AccountingEntryLine(entry=entry, **line_data))

        AccountingEntryLine.objects.bulk_create(lines_to_create)
        entry.refresh_from_db()
        return entry

    @transaction.atomic
    def update(self, instance, validated_data):
        lines_data = validated_data.pop("lines", None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if lines_data is not None:
            self.validate_lines(lines_data)
            instance.lines.all().delete()

            new_lines = []
            for index, line_data in enumerate(lines_data, start=1):
                line_data.setdefault("position", index)
                new_lines.append(AccountingEntryLine(entry=instance, **line_data))
            AccountingEntryLine.objects.bulk_create(new_lines)

        instance.refresh_from_db()
        return instance


class AccountingEntryPostSerializer(serializers.Serializer):
    """
    Serializer d'action pour valider une écriture.
    À utiliser dans une action DRF du genre:
    POST /accounting-entries/{id}/post/
    """

    def validate(self, attrs):
        entry = self.context["entry"]

        if entry.status == AccountingEntry.POSTED:
            raise serializers.ValidationError("Cette écriture est déjà validée.")

        if entry.status == AccountingEntry.CANCELLED:
            raise serializers.ValidationError("Une écriture annulée ne peut pas être validée.")

        if entry.period.status == AccountingPeriod.CLOSED:
            raise serializers.ValidationError("La période comptable est clôturée.")

        if not entry.lines.exists():
            raise serializers.ValidationError("Cette écriture ne contient aucune ligne.")

        if entry.lines.count() < 2:
            raise serializers.ValidationError("Une écriture doit contenir au moins deux lignes.")

        if not entry.is_balanced:
            raise serializers.ValidationError(
                f"L'écriture n'est pas équilibrée : débit={entry.total_debit} / crédit={entry.total_credit}."
            )

        return attrs

    def save(self, **kwargs):
        entry = self.context["entry"]
        request = self.context.get("request")

        entry.status = AccountingEntry.POSTED
        if request and request.user and request.user.is_authenticated:
            entry.validated_by = request.user
        from django.utils import timezone
        entry.validated_at = timezone.now()
        entry.save(update_fields=["status", "validated_by", "validated_at", "updated_at"])
        return entry


class AccountingEntryCancelSerializer(serializers.Serializer):
    """
    Serializer d'action pour annuler une écriture.
    À utiliser dans une action DRF du genre:
    POST /accounting-entries/{id}/cancel/
    """
    reason = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        entry = self.context["entry"]

        if entry.status == AccountingEntry.CANCELLED:
            raise serializers.ValidationError("Cette écriture est déjà annulée.")

        return attrs

    def save(self, **kwargs):
        entry = self.context["entry"]
        entry.status = AccountingEntry.CANCELLED
        entry.save(update_fields=["status", "updated_at"])
        return entry


# =========================================================
# MODÈLES EXISTANTS CONSERVÉS
# =========================================================

class ExpenseCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ExpenseCategory
        fields = (
            "id",
            "name",
            "color",
            "icon",
            "is_active",
            "order",
        )


class ExpenseSerializer(serializers.ModelSerializer):
    category_detail = ExpenseCategorySerializer(source="category", read_only=True)
    created_by_detail = UserMiniSerializer(source="created_by", read_only=True)
    validated_by_detail = UserMiniSerializer(source="validated_by", read_only=True)

    class Meta:
        model = Expense
        fields = (
            "id",
            "reference",
            "category",
            "category_detail",
            "label",
            "description",
            "amount",
            "status",
            "payment_method",
            "expense_date",
            "paid_at",
            "receipt",
            "created_by",
            "created_by_detail",
            "validated_by",
            "validated_by_detail",
            "notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "reference",
            "created_by",
            "validated_by",
            "created_at",
            "updated_at",
        )

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Le montant doit être supérieur à zéro.")
        return value

    def create(self, validated_data):
        request = self.context.get("request")
        if request and request.user and request.user.is_authenticated:
            validated_data["created_by"] = request.user
        return super().create(validated_data)


class SalaryPaymentSerializer(serializers.ModelSerializer):
    employee_detail = UserMiniSerializer(source="employee", read_only=True)
    created_by_detail = UserMiniSerializer(source="created_by", read_only=True)
    period_label = serializers.CharField(read_only=True)

    class Meta:
        model = SalaryPayment
        fields = (
            "id",
            "reference",
            "employee",
            "employee_detail",
            "period_month",
            "period_year",
            "period_label",
            "gross_amount",
            "deductions",
            "net_amount",
            "payment_method",
            "paid_at",
            "is_paid",
            "notes",
            "created_by",
            "created_by_detail",
            "created_at",
        )
        read_only_fields = (
            "reference",
            "net_amount",
            "created_by",
            "created_at",
        )

    def validate_period_month(self, value):
        if value < 1 or value > 12:
            raise serializers.ValidationError("Le mois doit être compris entre 1 et 12.")
        return value

    def validate(self, attrs):
        gross_amount = Decimal(attrs.get("gross_amount", getattr(self.instance, "gross_amount", 0)) or 0)
        deductions = Decimal(attrs.get("deductions", getattr(self.instance, "deductions", 0)) or 0)

        if gross_amount <= 0:
            raise serializers.ValidationError({
                "gross_amount": "Le salaire brut doit être supérieur à zéro."
            })

        if deductions < 0:
            raise serializers.ValidationError({
                "deductions": "Les retenues ne peuvent pas être négatives."
            })

        if deductions > gross_amount:
            raise serializers.ValidationError({
                "deductions": "Les retenues ne peuvent pas dépasser le salaire brut."
            })

        return attrs

    def create(self, validated_data):
        request = self.context.get("request")
        if request and request.user and request.user.is_authenticated:
            validated_data["created_by"] = request.user

        gross_amount = Decimal(validated_data.get("gross_amount") or 0)
        deductions = Decimal(validated_data.get("deductions") or 0)
        validated_data["net_amount"] = gross_amount - deductions

        return super().create(validated_data)

    def update(self, instance, validated_data):
        gross_amount = Decimal(validated_data.get("gross_amount", instance.gross_amount) or 0)
        deductions = Decimal(validated_data.get("deductions", instance.deductions) or 0)
        validated_data["net_amount"] = gross_amount - deductions
        return super().update(instance, validated_data)
    


class PayrollProfileSerializer(serializers.ModelSerializer):
    employee_detail = UserMiniSerializer(source="employee", read_only=True)
    third_party_detail = ThirdPartySerializer(source="third_party", read_only=True)
    account_salary_expense_detail = AccountMiniSerializer(source="account_salary_expense", read_only=True)
    account_salary_payable_detail = AccountMiniSerializer(source="account_salary_payable", read_only=True)

    class Meta:
        model = PayrollProfile
        fields = (
            "id",
            "employee",
            "employee_detail",
            "employee_code",
            "job_title",
            "salary_base",
            "payment_method",
            "third_party",
            "third_party_detail",
            "account_salary_expense",
            "account_salary_expense_detail",
            "account_salary_payable",
            "account_salary_payable_detail",
            "is_active",
            "created_at",
            "updated_at",
        )


class PayrollComponentSerializer(serializers.ModelSerializer):
    account_detail = AccountMiniSerializer(source="account", read_only=True)
    journal_detail = JournalSerializer(source="journal", read_only=True)

    class Meta:
        model = PayrollComponent
        fields = (
            "id",
            "code",
            "name",
            "component_type",
            "calculation_method",
            "amount",
            "rate",
            "account",
            "account_detail",
            "journal",
            "journal_detail",
            "label",
            "is_active",
            "is_taxable",
            "is_social",
            "created_at",
            "updated_at",
        )


class PayrollRunSerializer(serializers.ModelSerializer):
    period_detail = AccountingPeriodSerializer(source="period", read_only=True)
    journal_detail = JournalSerializer(source="journal", read_only=True)
    created_by_detail = UserMiniSerializer(source="created_by", read_only=True)
    validated_by_detail = UserMiniSerializer(source="validated_by", read_only=True)
    payslips_count = serializers.SerializerMethodField()

    class Meta:
        model = PayrollRun
        fields = (
            "id",
            "code",
            "period",
            "period_detail",
            "month",
            "year",
            "journal",
            "journal_detail",
            "status",
            "description",
            "created_by",
            "created_by_detail",
            "validated_by",
            "validated_by_detail",
            "validated_at",
            "payslips_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("code", "created_by", "validated_by", "validated_at")

    def get_payslips_count(self, obj):
        return obj.payslips.count()

    def create(self, validated_data):
        request = self.context.get("request")
        if request and request.user and request.user.is_authenticated:
            validated_data["created_by"] = request.user
        return super().create(validated_data)


class PayslipLineSerializer(serializers.ModelSerializer):
    component_detail = PayrollComponentSerializer(source="component", read_only=True)

    class Meta:
        model = PayslipLine
        fields = (
            "id",
            "component",
            "component_detail",
            "code",
            "label",
            "line_type",
            "base_amount",
            "rate",
            "amount",
            "position",
        )


class PayslipSerializer(serializers.ModelSerializer):
    employee_detail = UserMiniSerializer(source="employee", read_only=True)
    payroll_profile_detail = PayrollProfileSerializer(source="payroll_profile", read_only=True)
    payroll_run_detail = PayrollRunSerializer(source="payroll_run", read_only=True)
    third_party_detail = ThirdPartySerializer(source="third_party", read_only=True)
    accounting_entry_number = serializers.CharField(source="accounting_entry.entry_number", read_only=True)
    lines = PayslipLineSerializer(many=True, read_only=True)

    class Meta:
        model = Payslip
        fields = (
            "id",
            "payroll_run",
            "payroll_run_detail",
            "employee",
            "employee_detail",
            "payroll_profile",
            "payroll_profile_detail",
            "third_party",
            "third_party_detail",
            "reference",
            "status",
            "gross_salary",
            "taxable_salary",
            "employee_deductions",
            "employer_charges",
            "tax_deductions",
            "other_deductions",
            "net_salary",
            "payment_method",
            "paid_at",
            "accounting_entry",
            "accounting_entry_number",
            "notes",
            "pdf_file",
            "lines",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "reference",
            "gross_salary",
            "taxable_salary",
            "employee_deductions",
            "employer_charges",
            "tax_deductions",
            "other_deductions",
            "net_salary",
            "lines",
            "created_at",
            "updated_at",
        )


class PayrollRunGenerateSerializer(serializers.Serializer):
    def save(self, **kwargs):
        payroll_run = self.context["payroll_run"]
        return generate_payroll_run_payslips(payroll_run)