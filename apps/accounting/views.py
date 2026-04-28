from django.db.models import Q
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import (
    FiscalYear,
    AccountingPeriod,
    Journal,
    Account,
    ThirdParty,
    AuxiliaryAccount,
    JournalAccountConfig,
    AccountingEntry,
    ExpenseCategory,
    Expense,
    SalaryPayment,
)
from .serializers import (
    FiscalYearSerializer,
    AccountingPeriodSerializer,
    JournalSerializer,
    AccountSerializer,
    AccountMiniSerializer,
    ThirdPartySerializer,
    AuxiliaryAccountSerializer,
    JournalAccountConfigSerializer,
    AccountingEntryListSerializer,
    AccountingEntryDetailSerializer,
    AccountingEntryPostSerializer,
    AccountingEntryCancelSerializer,
    ExpenseCategorySerializer,
    ExpenseSerializer,
    SalaryPaymentSerializer,
)

from .models import PayrollProfile, PayrollComponent, PayrollRun, Payslip
from .serializers import (
    PayrollProfileSerializer,
    PayrollComponentSerializer,
    PayrollRunSerializer,
    PayslipSerializer,
    PayrollRunGenerateSerializer,
)

# =========================================================
# BASE VIEWSET
# =========================================================

class BaseAccountingViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]


# =========================================================
# EXERCICES ET PÉRIODES
# =========================================================

class FiscalYearViewSet(BaseAccountingViewSet):
    queryset = FiscalYear.objects.all().order_by("-start_date")
    serializer_class = FiscalYearSerializer
    filterset_fields = ["status", "is_active"]
    search_fields = ["code", "name"]
    ordering_fields = ["start_date", "end_date", "code", "name", "created_at"]

    @action(detail=False, methods=["get"], url_path="active")
    def active(self, request):
        qs = self.get_queryset().filter(is_active=True)
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)


class AccountingPeriodViewSet(BaseAccountingViewSet):
    queryset = AccountingPeriod.objects.select_related("fiscal_year").all().order_by("-start_date")
    serializer_class = AccountingPeriodSerializer
    filterset_fields = ["status", "is_active", "month", "year", "fiscal_year"]
    search_fields = ["code", "name", "fiscal_year__code", "fiscal_year__name"]
    ordering_fields = ["start_date", "end_date", "month", "year", "code", "created_at"]

    @action(detail=False, methods=["get"], url_path="open")
    def open_periods(self, request):
        qs = self.get_queryset().filter(status=AccountingPeriod.OPEN, is_active=True)
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)


# =========================================================
# PLAN COMPTABLE / TIERS / AUXILIAIRES
# =========================================================

class AccountViewSet(BaseAccountingViewSet):
    queryset = Account.objects.select_related("parent").prefetch_related("auxiliary_accounts").all().order_by("number")
    serializer_class = AccountSerializer
    filterset_fields = [
        "account_type",
        "normal_balance",
        "allows_auxiliary",
        "allows_third_party",
        "is_reconcilable",
        "is_active",
        "parent",
    ]
    search_fields = ["number", "name", "parent__number", "parent__name"]
    ordering_fields = ["number", "name", "created_at"]

    @action(detail=False, methods=["get"], url_path="mini")
    def mini(self, request):
        qs = self.filter_queryset(self.get_queryset())
        serializer = AccountMiniSerializer(qs, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"], url_path="active")
    def active(self, request):
        qs = self.filter_queryset(self.get_queryset().filter(is_active=True))
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)


class ThirdPartyViewSet(BaseAccountingViewSet):
    queryset = ThirdParty.objects.select_related("linked_user").all().order_by("name")
    serializer_class = ThirdPartySerializer
    filterset_fields = ["third_party_type", "is_active", "linked_user"]
    search_fields = [
        "code",
        "name",
        "phone",
        "email",
        "tax_identifier",
        "address",
        "linked_user__username",
        "linked_user__first_name",
        "linked_user__last_name",
    ]
    ordering_fields = ["code", "name", "created_at"]

    @action(detail=False, methods=["get"], url_path="active")
    def active(self, request):
        qs = self.filter_queryset(self.get_queryset().filter(is_active=True))
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)


class AuxiliaryAccountViewSet(BaseAccountingViewSet):
    queryset = AuxiliaryAccount.objects.select_related("account", "third_party").all().order_by("account__number", "code")
    serializer_class = AuxiliaryAccountSerializer
    filterset_fields = ["is_active", "account", "third_party", "account__account_type"]
    search_fields = [
        "code",
        "name",
        "account__number",
        "account__name",
        "third_party__code",
        "third_party__name",
    ]
    ordering_fields = ["code", "name", "created_at"]

    @action(detail=False, methods=["get"], url_path="by-account/(?P<account_id>[^/.]+)")
    def by_account(self, request, account_id=None):
        qs = self.get_queryset().filter(account_id=account_id, is_active=True)
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)


# =========================================================
# JOURNAUX ET CONFIGURATIONS
# =========================================================

class JournalViewSet(BaseAccountingViewSet):
    queryset = Journal.objects.select_related(
        "default_debit_account",
        "default_credit_account",
    ).all().order_by("code")
    serializer_class = JournalSerializer
    filterset_fields = ["journal_type", "is_active"]
    search_fields = ["code", "name", "description"]
    ordering_fields = ["code", "name", "next_sequence", "created_at"]

    @action(detail=False, methods=["get"], url_path="active")
    def active(self, request):
        qs = self.filter_queryset(self.get_queryset().filter(is_active=True))
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)


class JournalAccountConfigViewSet(BaseAccountingViewSet):
    queryset = JournalAccountConfig.objects.select_related(
        "journal",
        "account",
        "auxiliary_account",
    ).all().order_by("journal__code", "account__number")
    serializer_class = JournalAccountConfigSerializer
    filterset_fields = ["journal", "account", "movement_side", "is_default", "is_active"]
    search_fields = [
        "journal__code",
        "journal__name",
        "account__number",
        "account__name",
        "auxiliary_account__code",
        "auxiliary_account__name",
        "label",
    ]
    ordering_fields = ["created_at", "journal__code", "account__number"]

    @action(detail=False, methods=["get"], url_path="by-journal/(?P<journal_id>[^/.]+)")
    def by_journal(self, request, journal_id=None):
        qs = self.get_queryset().filter(journal_id=journal_id, is_active=True)
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)


# =========================================================
# ÉCRITURES COMPTABLES
# =========================================================

class AccountingEntryViewSet(BaseAccountingViewSet):
    queryset = (
        AccountingEntry.objects
        .select_related("journal", "period", "created_by", "validated_by")
        .prefetch_related("lines__account", "lines__auxiliary_account", "lines__third_party")
        .all()
        .order_by("-entry_date", "-created_at")
    )
    filterset_fields = [
        "journal",
        "period",
        "status",
        "source_module",
        "created_by",
        "validated_by",
    ]
    search_fields = [
        "entry_number",
        "reference",
        "description",
        "source_module",
        "source_id",
        "journal__code",
        "journal__name",
    ]
    ordering_fields = [
        "entry_date",
        "entry_number",
        "created_at",
        "validated_at",
    ]

    def get_serializer_class(self):
        if self.action == "list":
            return AccountingEntryListSerializer
        if self.action == "post_entry":
            return AccountingEntryPostSerializer
        if self.action == "cancel_entry":
            return AccountingEntryCancelSerializer
        return AccountingEntryDetailSerializer

    def get_queryset(self):
        queryset = super().get_queryset()

        entry_date_from = self.request.query_params.get("entry_date_from")
        entry_date_to = self.request.query_params.get("entry_date_to")
        reference = self.request.query_params.get("reference")
        q = self.request.query_params.get("q")

        if entry_date_from:
            queryset = queryset.filter(entry_date__gte=entry_date_from)

        if entry_date_to:
            queryset = queryset.filter(entry_date__lte=entry_date_to)

        if reference:
            queryset = queryset.filter(reference__icontains=reference)

        if q:
            queryset = queryset.filter(
                Q(entry_number__icontains=q)
                | Q(reference__icontains=q)
                | Q(description__icontains=q)
                | Q(source_module__icontains=q)
                | Q(source_id__icontains=q)
                | Q(journal__code__icontains=q)
                | Q(journal__name__icontains=q)
            )

        return queryset

    @action(detail=True, methods=["post"], url_path="post")
    def post_entry(self, request, pk=None):
        entry = self.get_object()
        serializer = self.get_serializer(
            data=request.data,
            context={"entry": entry, "request": request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        output = AccountingEntryDetailSerializer(entry, context={"request": request})
        return Response(output.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel_entry(self, request, pk=None):
        entry = self.get_object()
        serializer = self.get_serializer(
            data=request.data,
            context={"entry": entry, "request": request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        output = AccountingEntryDetailSerializer(entry, context={"request": request})
        return Response(output.data, status=status.HTTP_200_OK)

    @action(detail=False, methods=["get"], url_path="drafts")
    def drafts(self, request):
        qs = self.filter_queryset(self.get_queryset().filter(status=AccountingEntry.DRAFT))
        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = AccountingEntryListSerializer(page, many=True, context={"request": request})
            return self.get_paginated_response(serializer.data)

        serializer = AccountingEntryListSerializer(qs, many=True, context={"request": request})
        return Response(serializer.data)

    @action(detail=False, methods=["get"], url_path="posted")
    def posted(self, request):
        qs = self.filter_queryset(self.get_queryset().filter(status=AccountingEntry.POSTED))
        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = AccountingEntryListSerializer(page, many=True, context={"request": request})
            return self.get_paginated_response(serializer.data)

        serializer = AccountingEntryListSerializer(qs, many=True, context={"request": request})
        return Response(serializer.data)


# =========================================================
# MODÈLES EXISTANTS CONSERVÉS
# =========================================================

class ExpenseCategoryViewSet(BaseAccountingViewSet):
    queryset = ExpenseCategory.objects.all().order_by("order", "name")
    serializer_class = ExpenseCategorySerializer
    filterset_fields = ["is_active"]
    search_fields = ["name", "icon"]
    ordering_fields = ["order", "name"]


class ExpenseViewSet(BaseAccountingViewSet):
    queryset = (
        Expense.objects
        .select_related("category", "created_by", "validated_by")
        .all()
        .order_by("-expense_date", "-created_at")
    )
    serializer_class = ExpenseSerializer
    filterset_fields = ["status", "payment_method", "category", "created_by", "validated_by"]
    search_fields = ["reference", "label", "description", "notes"]
    ordering_fields = ["expense_date", "amount", "created_at"]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        queryset = super().get_queryset()

        expense_date_from = self.request.query_params.get("expense_date_from")
        expense_date_to = self.request.query_params.get("expense_date_to")

        if expense_date_from:
            queryset = queryset.filter(expense_date__gte=expense_date_from)

        if expense_date_to:
            queryset = queryset.filter(expense_date__lte=expense_date_to)

        return queryset


class SalaryPaymentViewSet(BaseAccountingViewSet):
    queryset = (
        SalaryPayment.objects
        .select_related("employee", "created_by")
        .all()
        .order_by("-period_year", "-period_month", "-created_at")
    )
    serializer_class = SalaryPaymentSerializer
    filterset_fields = ["employee", "period_month", "period_year", "payment_method", "is_paid"]
    search_fields = ["reference", "employee__username", "employee__first_name", "employee__last_name"]
    ordering_fields = ["period_year", "period_month", "gross_amount", "net_amount", "created_at"]

    @action(detail=False, methods=["get"], url_path="unpaid")
    def unpaid(self, request):
        qs = self.filter_queryset(self.get_queryset().filter(is_paid=False))
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)
    



class PayrollProfileViewSet(BaseAccountingViewSet):
    queryset = PayrollProfile.objects.select_related(
        "employee",
        "third_party",
        "account_salary_expense",
        "account_salary_payable",
    ).all().order_by("employee")
    serializer_class = PayrollProfileSerializer
    filterset_fields = ["is_active", "payment_method", "employee"]
    search_fields = ["employee_code", "job_title", "employee__username", "employee__first_name", "employee__last_name"]
    ordering_fields = ["created_at", "salary_base"]


class PayrollComponentViewSet(BaseAccountingViewSet):
    queryset = PayrollComponent.objects.select_related("account", "journal").all().order_by("component_type", "name")
    serializer_class = PayrollComponentSerializer
    filterset_fields = ["component_type", "calculation_method", "is_active", "is_taxable", "is_social"]
    search_fields = ["code", "name", "label"]
    ordering_fields = ["created_at", "name", "code"]


class PayrollRunViewSet(BaseAccountingViewSet):
    queryset = PayrollRun.objects.select_related(
        "period", "journal", "created_by", "validated_by"
    ).prefetch_related("payslips").all().order_by("-year", "-month")
    serializer_class = PayrollRunSerializer
    filterset_fields = ["month", "year", "status", "period", "journal"]
    search_fields = ["code", "description"]
    ordering_fields = ["created_at", "year", "month"]

    @action(detail=True, methods=["post"], url_path="generate")
    def generate(self, request, pk=None):
        payroll_run = self.get_object()
        serializer = PayrollRunGenerateSerializer(
            data=request.data,
            context={"payroll_run": payroll_run, "request": request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(PayrollRunSerializer(payroll_run, context={"request": request}).data)


class PayslipViewSet(BaseAccountingViewSet):
    queryset = Payslip.objects.select_related(
        "payroll_run",
        "employee",
        "payroll_profile",
        "third_party",
        "accounting_entry",
    ).prefetch_related("lines").all().order_by("-created_at")
    serializer_class = PayslipSerializer
    filterset_fields = ["payroll_run", "employee", "status", "payment_method"]
    search_fields = ["reference", "employee__username", "employee__first_name", "employee__last_name"]
    ordering_fields = ["created_at", "gross_salary", "net_salary"]

    @action(detail=False, methods=["get"], url_path="by-run/(?P<payroll_run_id>[^/.]+)")
    def by_run(self, request, payroll_run_id=None):
        qs = self.get_queryset().filter(payroll_run_id=payroll_run_id)
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)