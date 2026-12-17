from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
 
from apps.subscriptions.api.serializers import (
    SubscriptionCreateSerializer,
    SubscriptionDiscountSerializer,
    SubscriptionListQuerySerializer,
    SubscriptionReadSerializer,

    PaymentCreateSerializer, 
    PaymentReadSerializer, 
    PaymentListQuerySerializer
)
from apps.subscriptions.api.docs import (
    list_payments_docs, 
    create_payment_docs, 
    list_subscriptions_docs,
    create_subscription_docs,
    apply_discount_docs, 
)
from apps.subscriptions.services import  SubscriptionService, PaymentService
from apps.users.permissions import IsOwner, IsReceptionistOrOwner
from core.pagination import StandardPagination
 
 
class SubscriptionListCreateView(APIView):
    """GET & POST /api/v1/subscriptions/ — List, create, or early-renew subscriptions."""
 
    permission_classes = (IsReceptionistOrOwner,)

    @list_subscriptions_docs
    def get(self, request):
        self.response_message = "Subscriptions retrieved successfully."
        query_serializer = SubscriptionListQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)
        params = query_serializer.validated_data
 
        queryset = SubscriptionService.list_subscriptions(
            trainee_id=params.get("trainee_id"),
            status_filter=params.get("status"),
            has_debt=params.get("has_debt"),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = SubscriptionReadSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    @create_subscription_docs
    def post(self, request):
        self.response_message = "Subscription created successfully."
        serializer = SubscriptionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data
 
        subscription = SubscriptionService.create_subscription(
            actor=request.user,
            request=request,
            trainee_id=validated["trainee_id"],
            plan_id=validated["plan_id"],
            initial_payment=validated.get("initial_payment"),
            payment_notes=validated.get("payment_notes", ""),
        )
        return Response(
            SubscriptionReadSerializer(subscription).data,
            status=status.HTTP_201_CREATED,
        )
 
 
class SubscriptionDiscountView(APIView):
    """PATCH /api/v1/subscriptions/<id>/discount/ — Owner-only discount grant (BR-02)."""
 
    permission_classes = (IsOwner,)

    @apply_discount_docs
    def patch(self, request, id: int):
        self.response_message = "Subscription discount applied successfully."
        serializer = SubscriptionDiscountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
 
        subscription = SubscriptionService.apply_discount(
            actor=request.user,
            request=request,
            subscription_id=id,
            discount_amount=serializer.validated_data["discount_amount"],
        )
        return Response(
            SubscriptionReadSerializer(subscription).data,
            status=status.HTTP_200_OK,
        )

class PaymentListCreateView(APIView):
    """GET & POST /api/v1/payments/ — List and record subscription payments (BR-06)."""
 
    permission_classes = (IsReceptionistOrOwner,)

    @list_payments_docs
    def get(self, request):
        self.response_message = "Payments retrieved successfully."
        query_serializer = PaymentListQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)
        params = query_serializer.validated_data
 
        queryset = PaymentService.list_payments(
            subscription_id=params.get("subscription_id"),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = PaymentReadSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    @create_payment_docs
    def post(self, request):
        self.response_message = "Payment recorded successfully."
        serializer = PaymentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data
 
        payment = PaymentService.record_payment(
            actor=request.user,
            request=request,
            subscription_id=validated["subscription_id"],
            amount=validated["amount"],
            notes=validated.get("notes", ""),
        )
        return Response(
            PaymentReadSerializer(payment).data,
            status=status.HTTP_201_CREATED,
        )