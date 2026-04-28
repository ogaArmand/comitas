from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import (
    FiscalYearViewSet,
    AccountingPeriodViewSet,
    JournalViewSet,
    AccountViewSet,
    ThirdPartyViewSet,
    AuxiliaryAccountViewSet,
    JournalAccountConfigViewSet,
    AccountingEntryViewSet,
    ExpenseCategoryViewSet,
    ExpenseViewSet,
    SalaryPaymentViewSet,
    PayrollProfileViewSet,
    PayrollComponentViewSet, 
    PayrollRunViewSet,
    PayslipViewSet,   
)

router = DefaultRouter()
router.register(r"fiscal-years", FiscalYearViewSet, basename="accounting-fiscal-year")
router.register(r"periods", AccountingPeriodViewSet, basename="accounting-period")
router.register(r"journals", JournalViewSet, basename="accounting-journal")
router.register(r"accounts", AccountViewSet, basename="accounting-account")
router.register(r"third-parties", ThirdPartyViewSet, basename="accounting-third-party")
router.register(r"auxiliary-accounts", AuxiliaryAccountViewSet, basename="accounting-auxiliary-account")
router.register(r"journal-account-configs", JournalAccountConfigViewSet, basename="accounting-journal-account-config")
router.register(r"entries", AccountingEntryViewSet, basename="accounting-entry")
router.register(r"expense-categories", ExpenseCategoryViewSet, basename="accounting-expense-category")
router.register(r"expenses", ExpenseViewSet, basename="accounting-expense")
router.register(r"salary-payments", SalaryPaymentViewSet, basename="accounting-salary-payment")
router.register(r"payroll-profiles", PayrollProfileViewSet, basename="accounting-payroll-profile")
router.register(r"payroll-components", PayrollComponentViewSet, basename="accounting-payroll-component")
router.register(r"payroll-runs", PayrollRunViewSet, basename="accounting-payroll-run")
router.register(r"payslips", PayslipViewSet, basename="accounting-payslip")


urlpatterns = [
    path("", include(router.urls)),
    path("reports/", include("apps.accounting.urls_reports")),
]
# urlpatterns = router.urls