from decimal import Decimal
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum



# ══════════════════════════════════════════════════════════════════════
# OUTILS COMMUNS
# ══════════════════════════════════════════════════════════════════════

class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


# ══════════════════════════════════════════════════════════════════════
# EXERCICES ET PÉRIODES COMPTABLES
# ══════════════════════════════════════════════════════════════════════

class FiscalYear(TimeStampedModel):
    DRAFT = "draft"
    OPEN = "open"
    CLOSED = "closed"

    STATUS_CHOICES = [
        (DRAFT, "Brouillon"),
        (OPEN, "Ouvert"),
        (CLOSED, "Clôturé"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=20, unique=True, help_text="Ex: EX-2026")
    name = models.CharField(max_length=100, help_text="Ex: Exercice 2026")
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=DRAFT)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Exercice comptable"
        verbose_name_plural = "Exercices comptables"
        ordering = ["-start_date"]

    def __str__(self):
        return f"{self.name} ({self.start_date} → {self.end_date})"

    def clean(self):
        if self.start_date >= self.end_date:
            raise ValidationError("La date de début doit être antérieure à la date de fin.")


class AccountingPeriod(TimeStampedModel):
    DRAFT = "draft"
    OPEN = "open"
    CLOSED = "closed"

    STATUS_CHOICES = [
        (DRAFT, "Brouillon"),
        (OPEN, "Ouverte"),
        (CLOSED, "Clôturée"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    fiscal_year = models.ForeignKey(
        FiscalYear,
        on_delete=models.CASCADE,
        related_name="periods"
    )
    code = models.CharField(max_length=20, help_text="Ex: 2026-01")
    name = models.CharField(max_length=100, help_text="Ex: Janvier 2026")
    start_date = models.DateField()
    end_date = models.DateField()
    month = models.PositiveSmallIntegerField(null=True, blank=True)
    year = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=DRAFT)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Période comptable"
        verbose_name_plural = "Périodes comptables"
        ordering = ["-start_date"]
        unique_together = [("fiscal_year", "code")]

    def __str__(self):
        return self.name

    def clean(self):
        if self.start_date >= self.end_date:
            raise ValidationError("La date de début doit être antérieure à la date de fin.")
        if self.start_date < self.fiscal_year.start_date or self.end_date > self.fiscal_year.end_date:
            raise ValidationError("La période doit être comprise dans l'exercice comptable.")


# ══════════════════════════════════════════════════════════════════════
# JOURNAUX COMPTABLES
# ══════════════════════════════════════════════════════════════════════

class Journal(TimeStampedModel):
    SALE = "sale"
    PURCHASE = "purchase"
    MISC = "misc"
    BANK = "bank"
    CASH = "cash"
    PAYROLL = "payroll"

    TYPE_CHOICES = [
        (SALE, "Vente"),
        (PURCHASE, "Achat"),
        (MISC, "Opérations diverses"),
        (BANK, "Banque"),
        (CASH, "Caisse"),
        (PAYROLL, "Paie"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=10, unique=True, help_text="Ex: VT, AC, OD, BQ, CA, PA")
    name = models.CharField(max_length=100)
    journal_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    description = models.TextField(blank=True)

    sequence_prefix = models.CharField(max_length=20, blank=True, default="")
    next_sequence = models.PositiveIntegerField(default=1)

    default_debit_account = models.ForeignKey(
        "Account",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="journals_default_debit"
    )
    default_credit_account = models.ForeignKey(
        "Account",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="journals_default_credit"
    )

    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Journal"
        verbose_name_plural = "Journaux"
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.name}"

    def generate_entry_number(self):
        prefix = self.sequence_prefix or self.code
        number = f"{prefix}-{self.next_sequence:06d}"
        self.next_sequence += 1
        self.save(update_fields=["next_sequence", "updated_at"])
        return number


# ══════════════════════════════════════════════════════════════════════
# PLAN COMPTABLE
# ══════════════════════════════════════════════════════════════════════

class Account(TimeStampedModel):
    ASSET = "asset"
    LIABILITY = "liability"
    EQUITY = "equity"
    REVENUE = "revenue"
    EXPENSE = "expense"
    TREASURY = "treasury"
    THIRD_PARTY = "third_party"
    PAYROLL = "payroll"
    TAX = "tax"
    OTHER = "other"

    TYPE_CHOICES = [
        (ASSET, "Actif"),
        (LIABILITY, "Passif"),
        (EQUITY, "Capitaux propres"),
        (REVENUE, "Produit"),
        (EXPENSE, "Charge"),
        (TREASURY, "Trésorerie"),
        (THIRD_PARTY, "Tiers"),
        (PAYROLL, "Paie"),
        (TAX, "Fiscal / Social"),
        (OTHER, "Autre"),
    ]

    DEBIT = "debit"
    CREDIT = "credit"

    NORMAL_BALANCE_CHOICES = [
        (DEBIT, "Débiteur"),
        (CREDIT, "Créditeur"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=20, unique=True, help_text="Ex: 571, 512, 411, 401, 701")
    name = models.CharField(max_length=255)
    account_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default=OTHER)
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="children"
    )
    normal_balance = models.CharField(
        max_length=10,
        choices=NORMAL_BALANCE_CHOICES,
        default=DEBIT
    )
    allows_auxiliary = models.BooleanField(default=False, help_text="Autorise les sous-comptes / comptes auxiliaires")
    allows_third_party = models.BooleanField(default=False, help_text="Autorise l'association à un tiers")
    is_reconcilable = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Compte comptable"
        verbose_name_plural = "Comptes comptables"
        ordering = ["number"]

    def __str__(self):
        return f"{self.number} - {self.name}"


class ThirdParty(TimeStampedModel):
    CUSTOMER = "customer"
    SUPPLIER = "supplier"
    EMPLOYEE = "employee"
    INSURANCE = "insurance"
    STATE = "state"
    OTHER = "other"

    TYPE_CHOICES = [
        (CUSTOMER, "Client"),
        (SUPPLIER, "Fournisseur"),
        (EMPLOYEE, "Employé"),
        (INSURANCE, "Organisme"),
        (STATE, "État / Administration"),
        (OTHER, "Autre"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    third_party_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default=OTHER)
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=255)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    tax_identifier = models.CharField(max_length=100, blank=True)
    linked_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="third_parties"
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Tiers"
        verbose_name_plural = "Tiers"
        ordering = ["name"]

    def __str__(self):
        return f"{self.code} - {self.name}"


class AuxiliaryAccount(TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    account = models.ForeignKey(
        Account,
        on_delete=models.CASCADE,
        related_name="auxiliary_accounts"
    )
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=255)
    third_party = models.ForeignKey(
        ThirdParty,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="auxiliary_accounts"
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Compte auxiliaire"
        verbose_name_plural = "Comptes auxiliaires"
        ordering = ["account__number", "code"]
        unique_together = [("account", "code")]

    def __str__(self):
        return f"{self.account.number}.{self.code} - {self.name}"

    def clean(self):
        if not self.account.allows_auxiliary:
            raise ValidationError("Ce compte n'autorise pas les comptes auxiliaires.")


# ══════════════════════════════════════════════════════════════════════
# CONFIGURATION DES COMPTES PAR JOURNAL
# ══════════════════════════════════════════════════════════════════════

class JournalAccountConfig(TimeStampedModel):
    DEBIT = "debit"
    CREDIT = "credit"
    BOTH = "both"

    SIDE_CHOICES = [
        (DEBIT, "Débit"),
        (CREDIT, "Crédit"),
        (BOTH, "Les deux"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    journal = models.ForeignKey(
        Journal,
        on_delete=models.CASCADE,
        related_name="account_configs"
    )
    account = models.ForeignKey(
        Account,
        on_delete=models.CASCADE,
        related_name="journal_configs"
    )
    auxiliary_account = models.ForeignKey(
        AuxiliaryAccount,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="journal_configs"
    )
    label = models.CharField(max_length=255, help_text="Libellé par défaut")
    movement_side = models.CharField(max_length=10, choices=SIDE_CHOICES, default=BOTH)
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Configuration journal / compte"
        verbose_name_plural = "Configurations journal / compte"
        ordering = ["journal__code", "account__number"]

    def __str__(self):
        return f"{self.journal.code} - {self.account.number} - {self.label}"


# ══════════════════════════════════════════════════════════════════════
# ÉCRITURES COMPTABLES
# ══════════════════════════════════════════════════════════════════════

class AccountingEntry(TimeStampedModel):
    DRAFT = "draft"
    POSTED = "posted"
    CANCELLED = "cancelled"

    STATUS_CHOICES = [
        (DRAFT, "Brouillon"),
        (POSTED, "Validée"),
        (CANCELLED, "Annulée"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    journal = models.ForeignKey(
        Journal,
        on_delete=models.PROTECT,
        related_name="entries"
    )
    period = models.ForeignKey(
        AccountingPeriod,
        on_delete=models.PROTECT,
        related_name="entries"
    )
    entry_number = models.CharField(max_length=30, unique=True, blank=True)
    entry_date = models.DateField()
    reference = models.CharField(max_length=100, blank=True)
    description = models.CharField(max_length=255)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=DRAFT)

    source_module = models.CharField(
        max_length=50,
        blank=True,
        help_text="Ex: expense, invoice, payroll, manual, bank, cash"
    )
    source_id = models.CharField(max_length=100, blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="accounting_entries_created"
    )
    validated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="accounting_entries_validated"
    )
    validated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Écriture comptable"
        verbose_name_plural = "Écritures comptables"
        ordering = ["-entry_date", "-created_at"]

    def __str__(self):
        return f"{self.entry_number} - {self.description}"

    def clean(self):
        if self.period.status == AccountingPeriod.CLOSED:
            raise ValidationError("Impossible d'enregistrer une écriture dans une période clôturée.")
        if self.entry_date < self.period.start_date or self.entry_date > self.period.end_date:
            raise ValidationError("La date de l'écriture doit appartenir à la période comptable.")

    @property
    def total_debit(self):
        return self.lines.aggregate(total=Sum("debit"))["total"] or Decimal("0.00")

    @property
    def total_credit(self):
        return self.lines.aggregate(total=Sum("credit"))["total"] or Decimal("0.00")

    @property
    def is_balanced(self):
        return self.total_debit == self.total_credit

    def save(self, *args, **kwargs):
        if not self.entry_number and self.journal_id:
            self.entry_number = self.journal.generate_entry_number()
        super().save(*args, **kwargs)


class AccountingEntryLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    entry = models.ForeignKey(
        AccountingEntry,
        on_delete=models.CASCADE,
        related_name="lines"
    )
    account = models.ForeignKey(
        Account,
        on_delete=models.PROTECT,
        related_name="entry_lines"
    )
    auxiliary_account = models.ForeignKey(
        AuxiliaryAccount,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="entry_lines"
    )
    third_party = models.ForeignKey(
        ThirdParty,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="entry_lines"
    )
    label = models.CharField(max_length=255, blank=True)
    debit = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    credit = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    position = models.PositiveIntegerField(default=1)

    class Meta:
        verbose_name = "Ligne d'écriture"
        verbose_name_plural = "Lignes d'écritures"
        ordering = ["position", "id"]

    def __str__(self):
        return f"{self.account.number} - D:{self.debit} / C:{self.credit}"

    def clean(self):
        if self.debit < 0 or self.credit < 0:
            raise ValidationError("Le débit et le crédit doivent être positifs.")

        if self.debit > 0 and self.credit > 0:
            raise ValidationError("Une ligne ne peut pas avoir à la fois un débit et un crédit.")

        if self.debit == 0 and self.credit == 0:
            raise ValidationError("Une ligne doit avoir soit un débit, soit un crédit.")

        if self.auxiliary_account and self.auxiliary_account.account_id != self.account_id:
            raise ValidationError("Le compte auxiliaire ne correspond pas au compte principal.")

        if self.auxiliary_account and not self.account.allows_auxiliary:
            raise ValidationError("Ce compte n'autorise pas de compte auxiliaire.")

        if self.third_party and not self.account.allows_third_party:
            raise ValidationError("Ce compte n'autorise pas de tiers.")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


# ══════════════════════════════════════════════════════════════════════
# MODÈLES EXISTANTS CONSERVÉS TEMPORAIREMENT
# ══════════════════════════════════════════════════════════════════════

class ExpenseCategory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100)
    color = models.CharField(max_length=7, default="#185FA5", help_text="Couleur hex ex: #185FA5")
    icon = models.CharField(max_length=50, blank=True, help_text="Emoji ou classe icône")
    is_active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)
    account = models.ForeignKey("Account",on_delete=models.SET_NULL,null=True,blank=True,related_name="expense_categories")

    class Meta:
        verbose_name = "Catégorie de dépense"
        verbose_name_plural = "Catégories de dépenses"
        ordering = ["order", "name"]

    def __str__(self):
        return self.name


class Expense(models.Model):
    DRAFT = "draft"
    VALIDATED = "validated"
    PAID = "paid"
    CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (DRAFT, "Brouillon"),
        (VALIDATED, "Validée"),
        (PAID, "Payée"),
        (CANCELLED, "Annulée"),
    ]

    CASH = "cash"
    MOBILE_MONEY = "mobile_money"
    WAVE = "wave"
    BANK_TRANSFER = "bank_transfer"
    CARD = "card"
    PAYMENT_CHOICES = [
        (CASH, "Espèces"),
        (MOBILE_MONEY, "Mobile Money"),
        (WAVE, "Wave"),
        (BANK_TRANSFER, "Virement bancaire"),
        (CARD, "Carte bancaire"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference = models.CharField(max_length=25, unique=True, editable=False)
    category = models.ForeignKey(
        ExpenseCategory, on_delete=models.PROTECT,
        related_name="expenses", null=True, blank=True
    )
    supplier = models.ForeignKey(
    'ThirdParty',
    on_delete=models.SET_NULL,
    null=True, blank=True,
    related_name='expenses',
    limit_choices_to={'third_party_type': 'supplier'},
    verbose_name='Fournisseur',
    )
    label = models.CharField(max_length=200, help_text="Description courte de la dépense")
    description = models.TextField(blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=DRAFT)
    payment_method = models.CharField(
        max_length=20,
        choices=PAYMENT_CHOICES,
        blank=True,
        default=CASH
    )
    expense_date = models.DateField()
    paid_at = models.DateTimeField(null=True, blank=True)
    receipt = models.FileField(
        upload_to="expenses/receipts/",
        null=True,
        blank=True,
        help_text="Justificatif (PDF ou image)"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="expenses_created"
    )
    validated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="expenses_validated"
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Dépense"
        verbose_name_plural = "Dépenses"
        ordering = ["-expense_date", "-created_at"]

    def __str__(self):
        return f"{self.reference} – {self.label}"

    def save(self, *args, **kwargs):
        if not self.reference:
            from datetime import date
            count = Expense.objects.count() + 1
            self.reference = f"DEP-{date.today().year}-{count:04d}"
        super().save(*args, **kwargs)


class SalaryPayment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference = models.CharField(max_length=25, unique=True, editable=False)
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="salary_payments"
    )
    period_month = models.PositiveSmallIntegerField(help_text="Mois (1-12)")
    period_year = models.PositiveSmallIntegerField(help_text="Année")
    gross_amount = models.DecimalField(max_digits=12, decimal_places=2, help_text="Salaire brut")
    deductions = models.DecimalField(max_digits=12, decimal_places=2, default=0, help_text="Retenues")
    net_amount = models.DecimalField(max_digits=12, decimal_places=2, help_text="Salaire net")
    payment_method = models.CharField(
        max_length=20,
        default="bank_transfer",
        choices=Expense.PAYMENT_CHOICES
    )
    paid_at = models.DateTimeField(null=True, blank=True)
    is_paid = models.BooleanField(default=False)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="salaries_created"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Paiement de salaire"
        verbose_name_plural = "Paiements de salaires"
        ordering = ["-period_year", "-period_month"]
        unique_together = [("employee", "period_month", "period_year")]

    def __str__(self):
        if hasattr(self.employee, "get_full_name"):
            name = self.employee.get_full_name() or self.employee.username
        else:
            name = getattr(self.employee, "username", str(self.employee))
        return f"Salaire {name} – {self.period_month:02d}/{self.period_year}"

    def save(self, *args, **kwargs):
        if not self.reference:
            count = SalaryPayment.objects.count() + 1
            self.reference = f"SAL-{self.period_year}-{count:04d}"
        if not self.net_amount:
            self.net_amount = Decimal(self.gross_amount) - Decimal(self.deductions)
        super().save(*args, **kwargs)

    @property
    def period_label(self):
        months = ["Jan", "Fév", "Mar", "Avr", "Mai", "Jun", "Jul", "Aoû", "Sep", "Oct", "Nov", "Déc"]
        return f"{months[self.period_month - 1]} {self.period_year}"
    






class PayrollProfile(TimeStampedModel):
    BANK_TRANSFER = "bank_transfer"
    CASH = "cash"
    MOBILE_MONEY = "mobile_money"

    PAYMENT_METHOD_CHOICES = [
        (BANK_TRANSFER, "Virement bancaire"),
        (CASH, "Espèces"),
        (MOBILE_MONEY, "Mobile Money"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="payroll_profile"
    )
    employee_code = models.CharField(max_length=30, blank=True)
    job_title = models.CharField(max_length=150, blank=True)

    salary_base = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    payment_method = models.CharField(
        max_length=20,
        choices=PAYMENT_METHOD_CHOICES,
        default=BANK_TRANSFER
    )

    third_party = models.ForeignKey(
        "ThirdParty",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payroll_profiles"
    )

    account_salary_expense = models.ForeignKey(
        "Account",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payroll_salary_expense_profiles"
    )
    account_salary_payable = models.ForeignKey(
        "Account",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payroll_salary_payable_profiles"
    )

    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Profil de paie"
        verbose_name_plural = "Profils de paie"
        ordering = ["employee"]

    def __str__(self):
        if hasattr(self.employee, "get_full_name"):
            name = self.employee.get_full_name() or self.employee.username
        else:
            name = getattr(self.employee, "username", str(self.employee))
        return f"Profil paie - {name}"


class PayrollComponent(TimeStampedModel):
    EARNING = "earning"
    DEDUCTION = "deduction"
    EMPLOYER_CHARGE = "employer_charge"
    TAX = "tax"

    COMPONENT_TYPE_CHOICES = [
        (EARNING, "Gain"),
        (DEDUCTION, "Retenue salariale"),
        (EMPLOYER_CHARGE, "Charge patronale"),
        (TAX, "Retenue fiscale"),
    ]

    FIXED = "fixed"
    PERCENTAGE = "percentage"
    MANUAL = "manual"

    CALCULATION_METHOD_CHOICES = [
        (FIXED, "Montant fixe"),
        (PERCENTAGE, "Pourcentage"),
        (MANUAL, "Saisie manuelle"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=150)
    component_type = models.CharField(max_length=20, choices=COMPONENT_TYPE_CHOICES)
    calculation_method = models.CharField(
        max_length=20,
        choices=CALCULATION_METHOD_CHOICES,
        default=MANUAL
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    rate = models.DecimalField(
        max_digits=7,
        decimal_places=4,
        default=Decimal("0.00"),
        help_text="Ex: 5.5 pour 5,5%"
    )
    account = models.ForeignKey(
        "Account",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payroll_components"
    )
    journal = models.ForeignKey(
        "Journal",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payroll_components"
    )
    label = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)
    is_taxable = models.BooleanField(default=False)
    is_social = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Composant de paie"
        verbose_name_plural = "Composants de paie"
        ordering = ["component_type", "name"]

    def __str__(self):
        return f"{self.code} - {self.name}"



class PayrollRun(TimeStampedModel):
    DRAFT = "draft"
    CALCULATED = "calculated"
    VALIDATED = "validated"
    POSTED = "posted"
    CANCELLED = "cancelled"

    STATUS_CHOICES = [
        (DRAFT, "Brouillon"),
        (CALCULATED, "Calculée"),
        (VALIDATED, "Validée"),
        (POSTED, "Comptabilisée"),
        (CANCELLED, "Annulée"),
    ]

    NORMAL = "normal"
    SUPPLEMENTARY = "supplementary"

    RUN_TYPE_CHOICES = [
        (NORMAL, "Paie normale"),
        (SUPPLEMENTARY, "Paie complémentaire"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30, unique=True, blank=True)
    period = models.ForeignKey(
        "AccountingPeriod",
        on_delete=models.PROTECT,
        related_name="payroll_runs"
    )
    month = models.PositiveSmallIntegerField()
    year = models.PositiveSmallIntegerField()
    journal = models.ForeignKey(
        "Journal",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payroll_runs"
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=DRAFT)

    run_type = models.CharField(
        max_length=20,
        choices=RUN_TYPE_CHOICES,
        default=NORMAL
    )
    parent_run = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supplementary_runs"
    )

    description = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payroll_runs_created"
    )
    validated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payroll_runs_validated"
    )
    validated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Lancement de paie"
        verbose_name_plural = "Lancements de paie"
        ordering = ["-year", "-month", "-created_at"]

    def __str__(self):
        label = f"Paie {self.month:02d}/{self.year}"
        if self.run_type == self.SUPPLEMENTARY:
            label += " - Complémentaire"
        return label

    def clean(self):
        if self.month < 1 or self.month > 12:
            raise ValidationError("Le mois doit être compris entre 1 et 12.")

    def save(self, *args, **kwargs):
        if not self.code:
            if self.run_type == self.SUPPLEMENTARY:
                base = f"PAY-SUP-{self.year}-{self.month:02d}"
                count = PayrollRun.objects.filter(
                    year=self.year,
                    month=self.month,
                    run_type=self.SUPPLEMENTARY
                ).count() + 1
                self.code = f"{base}-{count}"
            else:
                self.code = f"PAY-{self.year}-{self.month:02d}"
        super().save(*args, **kwargs)



class Payslip(TimeStampedModel):
    DRAFT = "draft"
    CALCULATED = "calculated"
    VALIDATED = "validated"
    PAID = "paid"
    CANCELLED = "cancelled"

    STATUS_CHOICES = [
        (DRAFT, "Brouillon"),
        (CALCULATED, "Calculé"),
        (VALIDATED, "Validé"),
        (PAID, "Payé"),
        (CANCELLED, "Annulé"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    payroll_run = models.ForeignKey(
        "PayrollRun",
        on_delete=models.CASCADE,
        related_name="payslips"
    )
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="payslips"
    )
    payroll_profile = models.ForeignKey(
        "PayrollProfile",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payslips"
    )
    third_party = models.ForeignKey(
        "ThirdParty",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payslips"
    )

    reference = models.CharField(max_length=80, unique=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=DRAFT)

    gross_salary = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    taxable_salary = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    employee_deductions = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    employer_charges = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    tax_deductions = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    other_deductions = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    net_salary = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))

    payment_method = models.CharField(max_length=20, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    accounting_entry = models.ForeignKey(
        "AccountingEntry",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payslips"
    )

    notes = models.TextField(blank=True)
    pdf_file = models.FileField(upload_to="payroll/payslips/", null=True, blank=True)

    class Meta:
        verbose_name = "Bulletin de salaire"
        verbose_name_plural = "Bulletins de salaire"
        ordering = ["-created_at"]
        unique_together = [("payroll_run", "employee")]

    def __str__(self):
        full_name = getattr(self.employee, "full_name", "") or ""
        if not full_name:
            first_name = getattr(self.employee, "first_name", "") or ""
            last_name = getattr(self.employee, "last_name", "") or ""
            full_name = f"{first_name} {last_name}".strip()
        if not full_name:
            full_name = getattr(self.employee, "email", str(self.employee))
        return f"Bulletin {self.reference or ''} - {full_name}"

    def save(self, *args, **kwargs):
        if not self.reference and self.payroll_run_id:
            run_code = (self.payroll_run.code or f"RUN-{self.payroll_run_id}").replace("/", "-")
            self.reference = f"BS-{run_code}-{str(self.employee_id)[:8]}"
        super().save(*args, **kwargs)




class PayslipLine(models.Model):
    EARNING = "earning"
    DEDUCTION = "deduction"
    EMPLOYER_CHARGE = "employer_charge"
    TAX = "tax"

    LINE_TYPE_CHOICES = [
        (EARNING, "Gain"),
        (DEDUCTION, "Retenue salariale"),
        (EMPLOYER_CHARGE, "Charge patronale"),
        (TAX, "Retenue fiscale"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    payslip = models.ForeignKey(
        Payslip,
        on_delete=models.CASCADE,
        related_name="lines"
    )
    component = models.ForeignKey(
        PayrollComponent,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payslip_lines"
    )
    code = models.CharField(max_length=30, blank=True)
    label = models.CharField(max_length=255)
    line_type = models.CharField(max_length=20, choices=LINE_TYPE_CHOICES)
    base_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    rate = models.DecimalField(max_digits=7, decimal_places=4, default=Decimal("0.00"))
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    position = models.PositiveIntegerField(default=1)

    class Meta:
        verbose_name = "Ligne de bulletin"
        verbose_name_plural = "Lignes de bulletin"
        ordering = ["position", "id"]

    def __str__(self):
        return f"{self.label} - {self.amount}"
    

class PayrollRunEmployee(TimeStampedModel):
    PENDING = "pending"
    APPROVED = "approved"
    GENERATED = "generated"
    CANCELLED = "cancelled"

    STATUS_CHOICES = [
        (PENDING, "En attente"),
        (APPROVED, "Approuvé"),
        (GENERATED, "Paie générée"),
        (CANCELLED, "Annulé"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    payroll_run = models.ForeignKey(
        "PayrollRun",
        on_delete=models.CASCADE,
        related_name="selected_employees"
    )
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="payroll_run_selections"
    )
    payroll_profile = models.ForeignKey(
        "PayrollProfile",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="run_selections"
    )
    is_selected = models.BooleanField(default=False)
    approved_by_dg = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=PENDING)
    note = models.CharField(max_length=255, blank=True)
    prepared_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payroll_runs_prepared"
    )
    launched_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payroll_runs_launched"
    )
    launched_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        verbose_name = "Employé sélectionné pour la paie"
        verbose_name_plural = "Employés sélectionnés pour la paie"
        unique_together = [("payroll_run", "employee")]
        ordering = ["employee"]

    def __str__(self):
        if hasattr(self.employee, "get_full_name"):
            name = self.employee.get_full_name() or self.employee.username
        else:
            name = getattr(self.employee, "username", str(self.employee))
        return f"{self.payroll_run.code} - {name}"
    





class PurchaseOrder(models.Model):
    """
    Bon de commande / Bon d'achat.

    Workflow :
        draft → approved → ordered → received → invoiced → paid → cancelled
    """

    # ── Statuts ───────────────────────────────────────────────────────────────
    DRAFT     = 'draft'
    APPROVED  = 'approved'
    ORDERED   = 'ordered'
    RECEIVED  = 'received'
    INVOICED  = 'invoiced'
    PAID      = 'paid'
    CANCELLED = 'cancelled'

    STATUS_CHOICES = [
        (DRAFT,     'Brouillon'),
        (APPROVED,  'Approuvé'),
        (ORDERED,   'Commandé'),
        (RECEIVED,  'Réceptionné'),
        (INVOICED,  'Facturé'),
        (PAID,      'Payé'),
        (CANCELLED, 'Annulé'),
    ]

    # ── Modes de paiement ─────────────────────────────────────────────────────
    CASH          = 'cash'
    MOBILE_MONEY  = 'mobile_money'
    WAVE          = 'wave'
    BANK_TRANSFER = 'bank_transfer'
    CARD          = 'card'
    PAYMENT_CHOICES = [
        (CASH,          'Espèces'),
        (MOBILE_MONEY,  'Mobile Money'),
        (WAVE,          'Wave'),
        (BANK_TRANSFER, 'Virement bancaire'),
        (CARD,          'Carte bancaire'),
    ]

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference   = models.CharField(max_length=30, unique=True, editable=False)

    # Fournisseur obligatoire
    supplier    = models.ForeignKey(
        'ThirdParty',
        on_delete=models.PROTECT,
        related_name='purchase_orders',
        limit_choices_to={'third_party_type': 'supplier'},
        verbose_name='Fournisseur',
    )

    status          = models.CharField(max_length=20, choices=STATUS_CHOICES, default=DRAFT)
    order_date      = models.DateField(help_text='Date du bon de commande')
    expected_date   = models.DateField(null=True, blank=True, help_text='Date de livraison prévue')
    delivery_date   = models.DateField(null=True, blank=True, help_text='Date de livraison réelle')

    # Finances
    tax_rate        = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal('18.00'))
    discount        = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    payment_method  = models.CharField(max_length=20, choices=PAYMENT_CHOICES,
                                       blank=True, default=BANK_TRANSFER)
    payment_terms   = models.CharField(max_length=100, blank=True,
                                       help_text='Ex: 30 jours net, paiement à la livraison')

    # Notes
    object_description = models.TextField(blank=True, help_text='Objet du bon de commande')
    notes           = models.TextField(blank=True)
    internal_notes  = models.TextField(blank=True, help_text='Notes internes (non imprimées)')

    # Traçabilité
    created_by      = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='purchase_orders_created',
    )
    approved_by     = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='purchase_orders_approved',
    )
    approved_at     = models.DateTimeField(null=True, blank=True)
    received_by     = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='purchase_orders_received',
    )
    received_at     = models.DateTimeField(null=True, blank=True)
    paid_at         = models.DateTimeField(null=True, blank=True)

    # Lien comptable
    accounting_entry_reception = models.ForeignKey(
        'AccountingEntry', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='purchase_orders_reception',
        help_text='Écriture comptable à la réception',
    )
    accounting_entry_payment = models.ForeignKey(
        'AccountingEntry', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='purchase_orders_payment',
        help_text='Écriture comptable au paiement',
    )

    # PDF généré
    pdf_file        = models.FileField(upload_to='purchase_orders/', null=True, blank=True)

    created_at      = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Bon de commande'
        verbose_name_plural = 'Bons de commande'
        ordering = ['-order_date', '-created_at']

    def __str__(self):
        return f"{self.reference} — {self.supplier.name}"

    def save(self, *args, **kwargs):
        if not self.reference:
            from datetime import date
            count = PurchaseOrder.objects.count() + 1
            self.reference = f"BC-{date.today().year}-{count:04d}"
        super().save(*args, **kwargs)

    # ── Calculs financiers ────────────────────────────────────────────────────
    @property
    def subtotal(self):
        return sum(line.total for line in self.lines.all())

    @property
    def tax_amount(self):
        return round(Decimal(str(self.subtotal)) * self.tax_rate / 100, 2)

    @property
    def total(self):
        return round(Decimal(str(self.subtotal)) + self.tax_amount - self.discount, 2)

    @property
    def total_ht(self):
        return round(Decimal(str(self.subtotal)) - self.discount, 2)

    # ── Statut comptable ──────────────────────────────────────────────────────
    @property
    def is_reception_posted(self):
        return self.accounting_entry_reception_id is not None

    @property
    def is_payment_posted(self):
        return self.accounting_entry_payment_id is not None

    @property
    def status_color(self):
        return {
            self.DRAFT:     'grey',
            self.APPROVED:  'blue',
            self.ORDERED:   'purple',
            self.RECEIVED:  'amber',
            self.INVOICED:  'orange',
            self.PAID:      'green',
            self.CANCELLED: 'red',
        }.get(self.status, 'grey')

    @property
    def status_icon(self):
        return {
            self.DRAFT:     '📝',
            self.APPROVED:  '✓',
            self.ORDERED:   '📦',
            self.RECEIVED:  '✅',
            self.INVOICED:  '🧾',
            self.PAID:      '💳',
            self.CANCELLED: '✕',
        }.get(self.status, '📝')


class PurchaseOrderLine(models.Model):
    """Ligne d'article d'un bon de commande."""

    id           = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.CASCADE, related_name='lines',
    )

    description  = models.CharField(max_length=300, help_text='Désignation de l\'article')
    reference    = models.CharField(max_length=100, blank=True, help_text='Référence article')
    quantity     = models.DecimalField(max_digits=10, decimal_places=3, default=Decimal('1.000'))
    unit         = models.CharField(max_length=20, blank=True, default='unité',
                                    help_text='Unité (unité, kg, litre, boîte...)')
    unit_price   = models.DecimalField(max_digits=12, decimal_places=2)

    # Compte de charge pour l'écriture comptable (6xx)
    account      = models.ForeignKey(
        'Account', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='purchase_order_lines',
        limit_choices_to={'number__startswith': '6'},
        help_text='Compte de charge OHADA (6xx)',
    )

    order        = models.PositiveIntegerField(default=0)
    notes        = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = 'Ligne de bon de commande'
        verbose_name_plural = 'Lignes de bon de commande'
        ordering = ['order', 'id']

    def __str__(self):
        return f"{self.description} × {self.quantity}"

    @property
    def total(self):
        return float(self.quantity) * float(self.unit_price)

    @property
    def total_decimal(self):
        from decimal import ROUND_HALF_UP
        result = Decimal(str(self.quantity)) * Decimal(str(self.unit_price))
        return result.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
