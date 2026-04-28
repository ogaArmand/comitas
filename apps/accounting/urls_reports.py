from django.urls import path

from .views_reports import (
    BalanceReportAPIView,
    GeneralLedgerReportAPIView,
    ThirdPartyBalanceReportAPIView,
    ThirdPartyLedgerReportAPIView,
)

urlpatterns = [
    path("balance/", BalanceReportAPIView.as_view(), name="accounting-report-balance"),
    path("general-ledger/", GeneralLedgerReportAPIView.as_view(), name="accounting-report-general-ledger"),
    path("third-party-balance/", ThirdPartyBalanceReportAPIView.as_view(), name="accounting-report-third-party-balance"),
    path("third-party-ledger/", ThirdPartyLedgerReportAPIView.as_view(), name="accounting-report-third-party-ledger"),
]