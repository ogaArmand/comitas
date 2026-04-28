from rest_framework import serializers


class BalanceRowSerializer(serializers.Serializer):
    account_id = serializers.UUIDField()
    account_number = serializers.CharField()
    account_name = serializers.CharField()
    account_type = serializers.CharField()
    normal_balance = serializers.CharField()
    total_debit = serializers.DecimalField(max_digits=18, decimal_places=2)
    total_credit = serializers.DecimalField(max_digits=18, decimal_places=2)
    balance_debit = serializers.DecimalField(max_digits=18, decimal_places=2)
    balance_credit = serializers.DecimalField(max_digits=18, decimal_places=2)
    net_balance = serializers.DecimalField(max_digits=18, decimal_places=2)


class BalanceSummarySerializer(serializers.Serializer):
    total_debit = serializers.DecimalField(max_digits=18, decimal_places=2)
    total_credit = serializers.DecimalField(max_digits=18, decimal_places=2)
    is_balanced = serializers.BooleanField()


class BalanceReportSerializer(serializers.Serializer):
    rows = BalanceRowSerializer(many=True)
    summary = BalanceSummarySerializer()


class GeneralLedgerEntrySerializer(serializers.Serializer):
    entry_id = serializers.UUIDField()
    entry_number = serializers.CharField()
    entry_date = serializers.DateField()
    journal_code = serializers.CharField()
    journal_name = serializers.CharField()
    reference = serializers.CharField(allow_blank=True, allow_null=True)
    description = serializers.CharField()
    line_label = serializers.CharField(allow_blank=True, allow_null=True)
    third_party_id = serializers.UUIDField(allow_null=True)
    third_party_code = serializers.CharField(allow_null=True)
    third_party_name = serializers.CharField(allow_null=True)
    auxiliary_account_id = serializers.UUIDField(allow_null=True)
    auxiliary_account_code = serializers.CharField(allow_null=True)
    auxiliary_account_name = serializers.CharField(allow_null=True)
    debit = serializers.DecimalField(max_digits=18, decimal_places=2)
    credit = serializers.DecimalField(max_digits=18, decimal_places=2)
    running_balance = serializers.DecimalField(max_digits=18, decimal_places=2)


class GeneralLedgerAccountSerializer(serializers.Serializer):
    account_id = serializers.UUIDField()
    account_number = serializers.CharField()
    account_name = serializers.CharField()
    account_type = serializers.CharField()
    normal_balance = serializers.CharField()
    entries = GeneralLedgerEntrySerializer(many=True)
    total_debit = serializers.DecimalField(max_digits=18, decimal_places=2)
    total_credit = serializers.DecimalField(max_digits=18, decimal_places=2)
    net_balance = serializers.DecimalField(max_digits=18, decimal_places=2)


class GeneralLedgerReportSerializer(serializers.Serializer):
    accounts = GeneralLedgerAccountSerializer(many=True)


class ThirdPartyBalanceRowSerializer(serializers.Serializer):
    third_party_id = serializers.UUIDField()
    third_party_code = serializers.CharField()
    third_party_name = serializers.CharField()
    third_party_type = serializers.CharField()
    account_id = serializers.UUIDField()
    account_number = serializers.CharField()
    account_name = serializers.CharField()
    total_debit = serializers.DecimalField(max_digits=18, decimal_places=2)
    total_credit = serializers.DecimalField(max_digits=18, decimal_places=2)
    net_balance = serializers.DecimalField(max_digits=18, decimal_places=2)


class ThirdPartyBalanceReportSerializer(serializers.Serializer):
    rows = ThirdPartyBalanceRowSerializer(many=True)


class ThirdPartyLedgerEntrySerializer(serializers.Serializer):
    entry_id = serializers.UUIDField()
    entry_number = serializers.CharField()
    entry_date = serializers.DateField()
    journal_code = serializers.CharField()
    journal_name = serializers.CharField()
    reference = serializers.CharField(allow_blank=True, allow_null=True)
    description = serializers.CharField()
    line_label = serializers.CharField(allow_blank=True, allow_null=True)
    debit = serializers.DecimalField(max_digits=18, decimal_places=2)
    credit = serializers.DecimalField(max_digits=18, decimal_places=2)
    running_balance = serializers.DecimalField(max_digits=18, decimal_places=2)
    auxiliary_account_id = serializers.UUIDField(allow_null=True)
    auxiliary_account_code = serializers.CharField(allow_null=True)
    auxiliary_account_name = serializers.CharField(allow_null=True)


class ThirdPartyLedgerGroupSerializer(serializers.Serializer):
    third_party_id = serializers.UUIDField()
    third_party_code = serializers.CharField()
    third_party_name = serializers.CharField()
    third_party_type = serializers.CharField()
    account_id = serializers.UUIDField()
    account_number = serializers.CharField()
    account_name = serializers.CharField()
    entries = ThirdPartyLedgerEntrySerializer(many=True)
    total_debit = serializers.DecimalField(max_digits=18, decimal_places=2)
    total_credit = serializers.DecimalField(max_digits=18, decimal_places=2)
    net_balance = serializers.DecimalField(max_digits=18, decimal_places=2)


class ThirdPartyLedgerReportSerializer(serializers.Serializer):
    third_parties = ThirdPartyLedgerGroupSerializer(many=True)