from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.finance.api.serializers import (
    AuditLogListQuerySerializer,
    AuditLogReadSerializer,
    FinancialReportQuerySerializer,
    FinancialReportReadSerializer,
    FinancialTransactionCreateSerializer,
    FinancialTransactionListQuerySerializer,
    FinancialTransactionReadSerializer,
    SupplyRequestCreateSerializer,
    SupplyRequestDecisionSerializer,
    SupplyRequestListQuerySerializer,
    SupplyRequestReadSerializer,
)
from apps.finance.services import (
    AuditLogService,
    FinanceLedgerService,
    FinancialReportService,
    SupplyRequestService,
)
from apps.finance.throttles import (
    FinanceTransactionWriteRateThrottle,
    SupplyDecisionRateThrottle, 
    SupplyRequestWriteRateThrottle, 
)
from apps.finance.api.docs import (
    list_audit_logs_docs, 
    list_transactions_docs, 
    create_transaction_docs, 
    create_supply_request_docs, 
    financial_report_docs, 
    list_supply_requests_docs, 
    decide_supply_request_docs, 
)
from apps.users.permissions import IsOwner, IsReceptionistOrOwner

from core.pagination import StandardPagination


class SupplyRequestListCreateView(APIView):
    permission_classes = (IsReceptionistOrOwner,)

    # Custom Rate Limit on request supplies
    def get_throttles(self):
        if self.request.method == "POST":
            return [SupplyRequestWriteRateThrottle()]
        return super().get_throttles()

    @list_supply_requests_docs
    def get(self, request):
        self.response_message = "Supply requests retrieved successfully."
        query_serializer = SupplyRequestListQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)
        queryset = SupplyRequestService.list_requests(
            status_filter=query_serializer.validated_data.get("status"),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(SupplyRequestReadSerializer(page, many=True).data)

    @create_supply_request_docs
    def post(self, request):
        self.response_message = "Supply request submitted successfully."
        serializer = SupplyRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        supply_request = SupplyRequestService.create_request(
            actor=request.user,
            request=request,
            item_name=serializer.validated_data["item_name"],
            estimated_cost=serializer.validated_data["estimated_cost"],
        )
        return Response(SupplyRequestReadSerializer(supply_request).data, status=status.HTTP_201_CREATED)


class SupplyRequestDecisionView(APIView):
    permission_classes = (IsOwner,)
    throttle_classes = (SupplyDecisionRateThrottle,)

    @decide_supply_request_docs
    def post(self, request, id: int):
        self.response_message = "Supply request decision recorded successfully."
        serializer = SupplyRequestDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        supply_request = SupplyRequestService.decide_request(
            actor=request.user,
            request=request,
            supply_request_id=id,
            decision=serializer.validated_data["decision"],
        )
        return Response(SupplyRequestReadSerializer(supply_request).data, status=status.HTTP_200_OK)


class FinancialTransactionListCreateView(APIView):
    permission_classes = (IsOwner,)

    def get_throttles(self):
        if self.request.method == "POST":
            return [FinanceTransactionWriteRateThrottle()]
        return super().get_throttles()

    @list_transactions_docs
    def get(self, request):
        self.response_message = "Financial transactions retrieved successfully."
        query_serializer = FinancialTransactionListQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)
        params = query_serializer.validated_data
        queryset = FinanceLedgerService.list_transactions(
            tx_type=params.get("type"),
            from_date=params.get("from_date"),
            to_date=params.get("to_date"),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(
            FinancialTransactionReadSerializer(page, many=True).data
        )

    @create_transaction_docs
    def post(self, request):
        self.response_message = "Financial transaction appended successfully."
        serializer = FinancialTransactionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data
        tx = FinanceLedgerService.append_transaction(
            actor=request.user,
            request=request,
            tx_type=validated.get("type"),
            amount=validated.get("amount"),
            description=validated.get("description", ""),
            reversed_transaction_id=validated.get("reversed_transaction_id"),
        )
        return Response(FinancialTransactionReadSerializer(tx).data, status=status.HTTP_201_CREATED)


class FinancialReportView(APIView):
    permission_classes = (IsOwner,)

    @financial_report_docs
    def get(self, request):
        self.response_message = "Financial report generated successfully."
        query_serializer = FinancialReportQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)
        params = query_serializer.validated_data
        report = FinancialReportService.generate_report(
            from_date=params["from_date"],
            to_date=params["to_date"],
        )
        return Response(FinancialReportReadSerializer(report).data, status=status.HTTP_200_OK)


class AuditLogListView(APIView):
    permission_classes = (IsOwner,)

    @list_audit_logs_docs
    def get(self, request):
        self.response_message = "Audit logs retrieved successfully."
        query_serializer = AuditLogListQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)
        params = query_serializer.validated_data
        queryset = AuditLogService.list_audit_logs(
            actor_id=params.get("actor_id"),
            action=params.get("action"),
            target_model=params.get("target_model"),
            from_date=params.get("from_date"),
            to_date=params.get("to_date"),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(AuditLogReadSerializer(page, many=True).data)
