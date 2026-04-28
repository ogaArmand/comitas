from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.response import Response

from .report_serializers import (
    BalanceReportSerializer,
    GeneralLedgerReportSerializer,
    ThirdPartyBalanceReportSerializer,
    ThirdPartyLedgerReportSerializer,
)
from .services import (
    build_balance_report,
    build_general_ledger,
    build_third_party_balance,
    build_third_party_ledger,
)


class BaseReportAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get_filters(self, request):
        return {
            "period_id": request.query_params.get("period"),
            "date_from": request.query_params.get("date_from"),
            "date_to": request.query_params.get("date_to"),
            "account_id": request.query_params.get("account"),
            "third_party_id": request.query_params.get("third_party"),
        }


class BalanceReportAPIView(BaseReportAPIView):
    def get(self, request, *args, **kwargs):
        filters = self.get_filters(request)
        data = build_balance_report(
            period_id=filters["period_id"],
            date_from=filters["date_from"],
            date_to=filters["date_to"],
        )
        serializer = BalanceReportSerializer(data)
        return Response(serializer.data)


class GeneralLedgerReportAPIView(BaseReportAPIView):
    def get(self, request, *args, **kwargs):
        filters = self.get_filters(request)
        data = build_general_ledger(
            period_id=filters["period_id"],
            date_from=filters["date_from"],
            date_to=filters["date_to"],
            account_id=filters["account_id"],
        )
        serializer = GeneralLedgerReportSerializer(data)
        return Response(serializer.data)


class ThirdPartyBalanceReportAPIView(BaseReportAPIView):
    def get(self, request, *args, **kwargs):
        filters = self.get_filters(request)
        data = build_third_party_balance(
            period_id=filters["period_id"],
            date_from=filters["date_from"],
            date_to=filters["date_to"],
            third_party_id=filters["third_party_id"],
        )
        serializer = ThirdPartyBalanceReportSerializer(data)
        return Response(serializer.data)


class ThirdPartyLedgerReportAPIView(BaseReportAPIView):
    def get(self, request, *args, **kwargs):
        filters = self.get_filters(request)
        data = build_third_party_ledger(
            period_id=filters["period_id"],
            date_from=filters["date_from"],
            date_to=filters["date_to"],
            third_party_id=filters["third_party_id"],
        )
        serializer = ThirdPartyLedgerReportSerializer(data)
        return Response(serializer.data)