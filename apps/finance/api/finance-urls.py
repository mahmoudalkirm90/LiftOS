from django.urls import path
 
from apps.finance.api.views import (
    FinancialReportView,
    FinancialTransactionListCreateView,
    SupplyRequestDecisionView,
    SupplyRequestListCreateView,
)
 
urlpatterns = [
    path("supply-requests/", SupplyRequestListCreateView.as_view(), name="supply-request-list-create"),
    path(
        "supply-requests/<int:id>/decision/",
        SupplyRequestDecisionView.as_view(),
        name="supply-request-decision",
    ),
    path(
        "finance/transactions/",
        FinancialTransactionListCreateView.as_view(),
        name="finance-transaction-list-create",
    ),
    path("reports/financial/", FinancialReportView.as_view(), name="financial-report"),
]