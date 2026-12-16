from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from apps.plans.models import SubscriptionPlan 
from apps.plans.services import create_plan, update_plan
from apps.plans.api.serializers import SubscriptionPlanSerializer
from apps.users.permissions import IsReceptionistOrOwner, IsOwner
from core.pagination import StandardPagination

class PlanListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsOwner()]
        return [IsReceptionistOrOwner()]
    
    def get(self, request):
        self.response_message = "Subscription plans retrieved successfully."
        queryset = SubscriptionPlan.objects.all()
        is_active = request.query_params.get("is_active")

        if is_active and is_active.lower()=="true":
            queryset = queryset.filter(is_active=True)
        elif is_active and is_active.lower()=="false":
            queryset = queryset.filter(is_active=False)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = SubscriptionPlanSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        self.response_message = "Subscription plan created successfully."
        subscription_plan_serializer = SubscriptionPlanSerializer(data=request.data)
        subscription_plan_serializer.is_valid(raise_exception=True)
        created_plan = create_plan(**subscription_plan_serializer.validated_data)
        return Response(
            SubscriptionPlanSerializer(created_plan).data,
            status=status.HTTP_201_CREATED,
        )

class PlanDetailView(APIView):
    permission_classes = [IsOwner]

    def patch(self, request, id: int):
        self.response_message = "Subscription plan updated successfully."
        plan =  get_object_or_404(SubscriptionPlan, id=id)
        subscription_plan_serializer = SubscriptionPlanSerializer(plan, data=request.data, partial=True)
        subscription_plan_serializer.is_valid(raise_exception=True)
        updated_plan = update_plan(plan=plan, validated_data=subscription_plan_serializer.validated_data)
        return Response(
            SubscriptionPlanSerializer(updated_plan).data,
            status=status.HTTP_200_OK,
        )       
    