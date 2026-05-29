from django.urls import path
from .views import (
    TicketListCreateView, TicketDetailView,
    TicketStatusUpdateView, AgentResponseCreateView,
)

urlpatterns = [
    path('tickets/', TicketListCreateView.as_view(), name='ticket_list_create'),
    path('tickets/<uuid:pk>/', TicketDetailView.as_view(), name='ticket_detail'),
    path('tickets/<uuid:pk>/status/', TicketStatusUpdateView.as_view(), name='ticket_status_update'),
    path('tickets/<uuid:pk>/response/', AgentResponseCreateView.as_view(), name='ticket_response'),
]
