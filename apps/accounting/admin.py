from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db.models import Sum
from django.utils.html import format_html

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
    PayrollProfile,
    PayrollComponent,
    PayrollRun,
    Payslip, 
    PayslipLine
)


# =========================================================
# OUTILS
# =========================================================

def yes_no_badge(value):
    color = "#16a34a" if value else "#dc2626"
    label = "Oui" if value else "Non"
    return format_html(
        '<span style="padding:4px 8px;border-radius:12px;color:white;'
        'background:{};font-size:12px;">{}</span>',
        color,
        label
    )


def status_badge(label, color):
    return format_html(
        '<span style="padding:4px 8px;border-radius:12px;color:white;'
        'background:{};font-size:12px;">{}</span>',
        color,
        label
    )


# =========================================================
# EXERCICES ET PÉRIODES
# =========================================================

@admin.register(FiscalYear)
class FiscalYearAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "start_date",
        "end_date",
        "status_badge_display",
        "is_active_badge",
        "created_at",
    )
    list_filter = ("status", "is_active", "start_date", "end_date")
    search_fields = ("code", "name")
    readonly_fields = ("created_at", "updated_at")
    ordering = ("-start_date",)

    fieldsets = (
        ("Informations générales", {
            "fields": ("code", "name", "status", "is_active")
        }),
        ("Période", {
            "fields": ("start_date", "end_date")
        }),
        ("Traçabilité", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",)
        }),
    )

    @admin.display(description="Statut")
    def status_badge_display(self, obj):
        colors = {
            "draft": "#6b7280",
            "open": "#2563eb",
            "closed": "#111827",
        }
        labels = {
            "draft": "Brouillon",
            "open": "Ouvert",
            "closed": "Clôturé",
        }
        return status_badge(labels.get(obj.status, obj.status), colors.get(obj.status, "#6b7280"))

    @admin.display(description="Actif")
    def is_active_badge(self, obj):
        return yes_no_badge(obj.is_active)


@admin.register(AccountingPeriod)
class AccountingPeriodAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "fiscal_year",
        "start_date",
        "end_date",
        "month",
        "year",
        "status_badge_display",
        "is_active_badge",
    )
    list_filter = ("status", "is_active", "year", "month", "fiscal_year")
    search_fields = ("code", "name", "fiscal_year__name", "fiscal_year__code")
    autocomplete_fields = ("fiscal_year",)
    readonly_fields = ("created_at", "updated_at")
    ordering = ("-start_date",)

    fieldsets = (
        ("Informations générales", {
            "fields": ("fiscal_year", "code", "name", "status", "is_active")
        }),
        ("Période", {
            "fields": ("start_date", "end_date", "month", "year")
        }),
        ("Traçabilité", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",)
        }),
    )

    @admin.display(description="Statut")
    def status_badge_display(self, obj):
        colors = {
            "draft": "#6b7280",
            "open": "#2563eb",
            "closed": "#111827",
        }
        labels = {
            "draft": "Brouillon",
            "open": "Ouverte",
            "closed": "Clôturée",
        }
        return status_badge(labels.get(obj.status, obj.status), colors.get(obj.status, "#6b7280"))

    @admin.display(description="Actif")
    def is_active_badge(self, obj):
        return yes_no_badge(obj.is_active)


# =========================================================
# JOURNAUX
# =========================================================

class JournalAccountConfigInline(admin.TabularInline):
    model = JournalAccountConfig
    extra = 1
    autocomplete_fields = ("account", "auxiliary_account")
    fields = (
        "account",
        "auxiliary_account",
        "label",
        "movement_side",
        "is_default",
        "is_active",
    )


@admin.register(Journal)
class JournalAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "journal_type",
        "sequence_prefix",
        "next_sequence",
        "default_debit_account",
        "default_credit_account",
        "is_active_badge",
    )
    list_filter = ("journal_type", "is_active")
    search_fields = ("code", "name", "description")
    autocomplete_fields = ("default_debit_account", "default_credit_account")
    readonly_fields = ("created_at", "updated_at")
    inlines = [JournalAccountConfigInline]

    fieldsets = (
        ("Informations générales", {
            "fields": ("code", "name", "journal_type", "description", "is_active")
        }),
        ("Numérotation", {
            "fields": ("sequence_prefix", "next_sequence")
        }),
        ("Comptes par défaut", {
            "fields": ("default_debit_account", "default_credit_account")
        }),
        ("Traçabilité", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",)
        }),
    )

    @admin.display(description="Actif")
    def is_active_badge(self, obj):
        return yes_no_badge(obj.is_active)


# =========================================================
# PLAN COMPTABLE
# =========================================================

class AuxiliaryAccountInline(admin.TabularInline):
    model = AuxiliaryAccount
    extra = 0
    fields = ("code", "name", "third_party", "is_active")
    autocomplete_fields = ("third_party",)


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = (
        "number",
        "name",
        "account_type",
        "parent",
        "normal_balance",
        "allows_auxiliary_badge",
        "allows_third_party_badge",
        "is_reconcilable_badge",
        "is_active_badge",
    )
    list_filter = (
        "account_type",
        "normal_balance",
        "allows_auxiliary",
        "allows_third_party",
        "is_reconcilable",
        "is_active",
    )
    search_fields = ("number", "name")
    autocomplete_fields = ("parent",)
    readonly_fields = ("created_at", "updated_at")
    ordering = ("number",)
    inlines = [AuxiliaryAccountInline]

    fieldsets = (
        ("Informations générales", {
            "fields": ("number", "name", "account_type", "parent", "is_active")
        }),
        ("Comportement du compte", {
            "fields": (
                "normal_balance",
                "allows_auxiliary",
                "allows_third_party",
                "is_reconcilable",
            )
        }),
        ("Traçabilité", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",)
        }),
    )

    @admin.display(description="Auxiliaire")
    def allows_auxiliary_badge(self, obj):
        return yes_no_badge(obj.allows_auxiliary)

    @admin.display(description="Tiers")
    def allows_third_party_badge(self, obj):
        return yes_no_badge(obj.allows_third_party)

    @admin.display(description="Rapprochable")
    def is_reconcilable_badge(self, obj):
        return yes_no_badge(obj.is_reconcilable)

    @admin.display(description="Actif")
    def is_active_badge(self, obj):
        return yes_no_badge(obj.is_active)


@admin.register(AuxiliaryAccount)
class AuxiliaryAccountAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "account",
        "third_party",
        "is_active_badge",
    )
    list_filter = ("is_active", "account__account_type")
    search_fields = (
        "code",
        "name",
        "account__number",
        "account__name",
        "third_party__code",
        "third_party__name",
    )
    autocomplete_fields = ("account", "third_party")
    readonly_fields = ("created_at", "updated_at")
    ordering = ("account__number", "code")

    fieldsets = (
        ("Informations générales", {
            "fields": ("account", "code", "name", "third_party", "is_active")
        }),
        ("Traçabilité", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",)
        }),
    )

    @admin.display(description="Actif")
    def is_active_badge(self, obj):
        return yes_no_badge(obj.is_active)


# =========================================================
# TIERS
# =========================================================

@admin.register(ThirdParty)
class ThirdPartyAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "third_party_type",
        "phone",
        "email",
        "tax_identifier",
        "linked_user",
        "is_active_badge",
    )
    list_filter = ("third_party_type", "is_active")
    search_fields = (
        "code",
        "name",
        "phone",
        "email",
        "tax_identifier",
        "address",
        "linked_user__username",
        "linked_user__first_name",
        "linked_user__last_name",
    )
    autocomplete_fields = ("linked_user",)
    readonly_fields = ("created_at", "updated_at")
    ordering = ("name",)

    fieldsets = (
        ("Informations générales", {
            "fields": ("third_party_type", "code", "name", "linked_user", "is_active")
        }),
        ("Contact", {
            "fields": ("phone", "email", "address")
        }),
        ("Informations fiscales", {
            "fields": ("tax_identifier",)
        }),
        ("Traçabilité", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",)
        }),
    )

    @admin.display(description="Actif")
    def is_active_badge(self, obj):
        return yes_no_badge(obj.is_active)


# =========================================================
# CONFIGURATION JOURNAL / COMPTE
# =========================================================

@admin.register(JournalAccountConfig)
class JournalAccountConfigAdmin(admin.ModelAdmin):
    list_display = (
        "journal",
        "account",
        "auxiliary_account",
        "label",
        "movement_side",
        "is_default_badge",
        "is_active_badge",
    )
    list_filter = ("journal", "movement_side", "is_default", "is_active")
    search_fields = (
        "journal__code",
        "journal__name",
        "account__number",
        "account__name",
        "auxiliary_account__code",
        "auxiliary_account__name",
        "label",
    )
    autocomplete_fields = ("journal", "account", "auxiliary_account")
    readonly_fields = ("created_at", "updated_at")

    fieldsets = (
        ("Configuration", {
            "fields": (
                "journal",
                "account",
                "auxiliary_account",
                "label",
                "movement_side",
                "is_default",
                "is_active",
            )
        }),
        ("Traçabilité", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",)
        }),
    )

    @admin.display(description="Par défaut")
    def is_default_badge(self, obj):
        return yes_no_badge(obj.is_default)

    @admin.display(description="Actif")
    def is_active_badge(self, obj):
        return yes_no_badge(obj.is_active)


# =========================================================
# ÉCRITURES COMPTABLES
# =========================================================

class AccountingEntryLineInline(admin.TabularInline):
    model = AccountingEntryLine
    extra = 2
    autocomplete_fields = ("account", "auxiliary_account", "third_party")
    fields = (
        "position",
        "account",
        "auxiliary_account",
        "third_party",
        "label",
        "debit",
        "credit",
    )


@admin.register(AccountingEntry)
class AccountingEntryAdmin(admin.ModelAdmin):
    list_display = (
        "entry_number",
        "entry_date",
        "journal",
        "period",
        "description",
        "status_badge_display",
        "total_debit_display",
        "total_credit_display",
        "balanced_badge",
        "created_by",
        "validated_by",
    )
    list_filter = (
        "status",
        "journal",
        "period",
        "entry_date",
        "source_module",
    )
    search_fields = (
        "entry_number",
        "reference",
        "description",
        "source_module",
        "source_id",
        "journal__code",
        "journal__name",
    )
    autocomplete_fields = (
        "journal",
        "period",
        "created_by",
        "validated_by",
    )
    readonly_fields = (
        "entry_number",
        "created_at",
        "updated_at",
        "validated_at",
        "total_debit_readonly",
        "total_credit_readonly",
        "is_balanced_readonly",
    )
    date_hierarchy = "entry_date"
    inlines = [AccountingEntryLineInline]
    actions = ["mark_as_posted", "mark_as_cancelled"]

    fieldsets = (
        ("Informations générales", {
            "fields": (
                "journal",
                "period",
                "entry_number",
                "entry_date",
                "reference",
                "description",
                "status",
            )
        }),
        ("Origine", {
            "fields": ("source_module", "source_id"),
            "classes": ("collapse",)
        }),
        ("Contrôle", {
            "fields": (
                "total_debit_readonly",
                "total_credit_readonly",
                "is_balanced_readonly",
            )
        }),
        ("Validation", {
            "fields": ("created_by", "validated_by", "validated_at")
        }),
        ("Traçabilité", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",)
        }),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            "journal", "period", "created_by", "validated_by"
        )

    @admin.display(description="Statut")
    def status_badge_display(self, obj):
        colors = {
            "draft": "#6b7280",
            "posted": "#16a34a",
            "cancelled": "#dc2626",
        }
        labels = {
            "draft": "Brouillon",
            "posted": "Validée",
            "cancelled": "Annulée",
        }
        return status_badge(labels.get(obj.status, obj.status), colors.get(obj.status, "#6b7280"))

    @admin.display(description="Total débit")
    def total_debit_display(self, obj):
        return f"{obj.total_debit:,.2f}"

    @admin.display(description="Total crédit")
    def total_credit_display(self, obj):
        return f"{obj.total_credit:,.2f}"

    @admin.display(description="Équilibrée")
    def balanced_badge(self, obj):
        return yes_no_badge(obj.is_balanced)

    @admin.display(description="Total débit")
    def total_debit_readonly(self, obj):
        if not obj.pk:
            return "0.00"
        return f"{obj.total_debit:,.2f}"

    @admin.display(description="Total crédit")
    def total_credit_readonly(self, obj):
        if not obj.pk:
            return "0.00"
        return f"{obj.total_credit:,.2f}"

    @admin.display(description="Écriture équilibrée")
    def is_balanced_readonly(self, obj):
        if not obj.pk:
            return "Non"
        return "Oui" if obj.is_balanced else "Non"

    def save_model(self, request, obj, form, change):
        if not obj.created_by_id and request.user.is_authenticated:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        entry = form.instance

        if entry.pk and not entry.is_balanced:
            self.message_user(
                request,
                (
                    f"L'écriture {entry.entry_number or ''} n'est pas équilibrée : "
                    f"débit={entry.total_debit} / crédit={entry.total_credit}"
                ),
                level=messages.WARNING,
            )

    @admin.action(description="Valider les écritures sélectionnées")
    def mark_as_posted(self, request, queryset):
        updated = 0
        skipped = 0

        for entry in queryset:
            if entry.status == AccountingEntry.CANCELLED:
                skipped += 1
                continue

            if not entry.is_balanced:
                skipped += 1
                continue

            if entry.period.status == AccountingPeriod.CLOSED:
                skipped += 1
                continue

            entry.status = AccountingEntry.POSTED
            entry.validated_by = request.user if request.user.is_authenticated else None
            entry.save()
            updated += 1

        if updated:
            self.message_user(request, f"{updated} écriture(s) validée(s).", level=messages.SUCCESS)
        if skipped:
            self.message_user(
                request,
                f"{skipped} écriture(s) ignorée(s) car annulées, déséquilibrées ou en période clôturée.",
                level=messages.WARNING,
            )

    @admin.action(description="Annuler les écritures sélectionnées")
    def mark_as_cancelled(self, request, queryset):
        updated = queryset.exclude(status=AccountingEntry.CANCELLED).update(status=AccountingEntry.CANCELLED)
        self.message_user(request, f"{updated} écriture(s) annulée(s).", level=messages.SUCCESS)


@admin.register(AccountingEntryLine)
class AccountingEntryLineAdmin(admin.ModelAdmin):
    list_display = (
        "entry",
        "position",
        "account",
        "auxiliary_account",
        "third_party",
        "label",
        "debit",
        "credit",
    )
    list_filter = (
        "account",
        "entry__journal",
        "entry__period",
        "entry__status",
    )
    search_fields = (
        "entry__entry_number",
        "entry__reference",
        "entry__description",
        "account__number",
        "account__name",
        "auxiliary_account__code",
        "auxiliary_account__name",
        "third_party__code",
        "third_party__name",
        "label",
    )
    autocomplete_fields = ("entry", "account", "auxiliary_account", "third_party")
    ordering = ("entry__entry_date", "entry__entry_number", "position")


# =========================================================
# MODÈLES ACTUELS CONSERVÉS
# =========================================================

@admin.register(ExpenseCategory)
class ExpenseCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "color_preview", "icon", "order", "is_active_badge")
    list_filter = ("is_active",)
    search_fields = ("name", "icon")
    ordering = ("order", "name")

    @admin.display(description="Couleur")
    def color_preview(self, obj):
        return format_html(
            '<span style="display:inline-block;width:18px;height:18px;'
            'border-radius:50%;background:{};border:1px solid #ddd;"></span> {}',
            obj.color,
            obj.color
        )

    @admin.display(description="Actif")
    def is_active_badge(self, obj):
        return yes_no_badge(obj.is_active)


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "label",
        "category",
        "amount",
        "status_badge_display",
        "payment_method",
        "expense_date",
        "created_by",
        "validated_by",
    )
    list_filter = ("status", "payment_method", "category", "expense_date")
    search_fields = ("reference", "label", "description", "notes")
    autocomplete_fields = ("category", "created_by", "validated_by")
    readonly_fields = ("reference", "created_at", "updated_at")
    date_hierarchy = "expense_date"

    fieldsets = (
        ("Informations générales", {
            "fields": (
                "reference",
                "category",
                "label",
                "description",
                "amount",
                "status",
            )
        }),
        ("Paiement", {
            "fields": ("payment_method", "expense_date", "paid_at", "receipt")
        }),
        ("Validation", {
            "fields": ("created_by", "validated_by", "notes")
        }),
        ("Traçabilité", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",)
        }),
    )

    @admin.display(description="Statut")
    def status_badge_display(self, obj):
        colors = {
            "draft": "#6b7280",
            "validated": "#2563eb",
            "paid": "#16a34a",
            "cancelled": "#dc2626",
        }
        labels = {
            "draft": "Brouillon",
            "validated": "Validée",
            "paid": "Payée",
            "cancelled": "Annulée",
        }
        return status_badge(labels.get(obj.status, obj.status), colors.get(obj.status, "#6b7280"))


@admin.register(SalaryPayment)
class SalaryPaymentAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "employee",
        "period_month",
        "period_year",
        "gross_amount",
        "deductions",
        "net_amount",
        "payment_method",
        "paid_badge",
        "paid_at",
    )
    list_filter = ("is_paid", "payment_method", "period_year", "period_month")
    search_fields = (
        "reference",
        "employee__username",
        "employee__first_name",
        "employee__last_name",
    )
    autocomplete_fields = ("employee", "created_by")
    readonly_fields = ("reference", "created_at")

    fieldsets = (
        ("Informations générales", {
            "fields": (
                "reference",
                "employee",
                "period_month",
                "period_year",
            )
        }),
        ("Montants", {
            "fields": (
                "gross_amount",
                "deductions",
                "net_amount",
            )
        }),
        ("Paiement", {
            "fields": (
                "payment_method",
                "is_paid",
                "paid_at",
            )
        }),
        ("Compléments", {
            "fields": ("notes", "created_by", "created_at")
        }),
    )

    @admin.display(description="Payé")
    def paid_badge(self, obj):
        return yes_no_badge(obj.is_paid)



class PayslipLineInline(admin.TabularInline):
    model = PayslipLine
    extra = 0
    fields = ("position", "code", "label", "line_type", "base_amount", "rate", "amount")
    readonly_fields = ("position", "code", "label", "line_type", "base_amount", "rate", "amount")
    can_delete = False


@admin.register(PayrollProfile)
class PayrollProfileAdmin(admin.ModelAdmin):
    list_display = ("employee", "employee_code", "job_title", "salary_base", "payment_method", "is_active")
    list_filter = ("is_active", "payment_method")
    search_fields = ("employee_code", "job_title", "employee__username", "employee__first_name", "employee__last_name")
    autocomplete_fields = ("employee", "third_party", "account_salary_expense", "account_salary_payable")


@admin.register(PayrollComponent)
class PayrollComponentAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "component_type", "calculation_method", "amount", "rate", "is_active")
    list_filter = ("component_type", "calculation_method", "is_active", "is_taxable", "is_social")
    search_fields = ("code", "name", "label")
    autocomplete_fields = ("account", "journal")


@admin.register(PayrollRun)
class PayrollRunAdmin(admin.ModelAdmin):
    list_display = ("code", "month", "year", "period", "journal", "status", "created_by")
    list_filter = ("status", "month", "year", "period")
    search_fields = ("code", "description")
    autocomplete_fields = ("period", "journal", "created_by", "validated_by")


@admin.register(Payslip)
class PayslipAdmin(admin.ModelAdmin):
    list_display = ("reference", "employee", "payroll_run", "gross_salary", "net_salary", "status", "payment_method")
    list_filter = ("status", "payment_method", "payroll_run")
    search_fields = ("reference", "employee__username", "employee__first_name", "employee__last_name")
    autocomplete_fields = ("payroll_run", "employee", "payroll_profile", "third_party", "accounting_entry")
    inlines = [PayslipLineInline]



from django.contrib import admin
from .models import Journal


