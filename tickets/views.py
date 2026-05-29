from rest_framework import generics, permissions, status
from rest_framework.response import Response
from django.utils import timezone
from django.db import transaction
from .models import Ticket, AgentResponse, TicketStatusHistory
from .serializers import (
    TicketCreateSerializer, TicketListSerializer, TicketDetailSerializer,
    TicketStatusUpdateSerializer, AgentResponseCreateSerializer,
)
from .tasks import analyze_ticket_task, send_ticket_confirmation_task, send_status_change_notification_task
from .websocket_publisher import publish_ticket_created, publish_ticket_updated
from accounts.permissions import IsAgent, IsAdmin


class TicketListCreateView(generics.ListCreateAPIView):
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return TicketCreateSerializer
        return TicketListSerializer

    def get_queryset(self):
        user = self.request.user
        if user.role in ('agent', 'admin'):
            return Ticket.objects.all().order_by('-created_at')
        return Ticket.objects.filter(user=user).order_by('-created_at')

    def perform_create(self, serializer):
        ticket = serializer.save(user=self.request.user)
        transaction.on_commit(lambda: self._safe_delay(ticket.id))

    def _safe_delay(self, ticket_id):
        try:
            analyze_ticket_task.delay(str(ticket_id))
        except Exception:
            pass
        try:
            send_ticket_confirmation_task.delay(str(ticket_id))
        except Exception:
            pass
        try:
            publish_ticket_created(str(ticket_id))
        except Exception:
            pass


class TicketDetailView(generics.RetrieveAPIView):
    serializer_class = TicketDetailSerializer

    def get_queryset(self):
        user = self.request.user
        if user.role in ('agent', 'admin'):
            return Ticket.objects.all()
        return Ticket.objects.filter(user=user)


class TicketStatusUpdateView(generics.UpdateAPIView):
    serializer_class = TicketStatusUpdateSerializer
    permission_classes = (permissions.IsAuthenticated, IsAgent)

    def get_queryset(self):
        return Ticket.objects.all()

    def update(self, request, *args, **kwargs):
        ticket = self.get_object()
        new_status = request.data.get('status')
        old_status = ticket.status

        allowed = {
            'open': ['in_progress'],
            'in_progress': ['resolved'],
            'resolved': ['open'] if request.user.role == 'admin' else [],
        }

        if new_status not in allowed.get(ticket.status, []):
            return Response(
                {'error': f'Invalid transition from {ticket.status} to {new_status}'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        ticket.status = new_status
        if new_status == 'resolved':
            ticket.resolved_at = timezone.now()
        ticket.save()

        TicketStatusHistory.objects.create(
            ticket=ticket,
            old_status=old_status,
            new_status=new_status,
            changed_by=request.user,
        )

        transaction.on_commit(lambda: self._safe_status_update(str(ticket.id), new_status))

        return Response(TicketDetailSerializer(ticket).data)

    def _safe_status_update(self, ticket_id, new_status):
        try:
            send_status_change_notification_task.delay(str(ticket_id), new_status)
        except Exception:
            pass
        try:
            publish_ticket_updated(str(ticket_id))
        except Exception:
            pass


class AgentResponseCreateView(generics.CreateAPIView):
    serializer_class = AgentResponseCreateSerializer
    permission_classes = (permissions.IsAuthenticated, IsAgent)

    def create(self, request, *args, **kwargs):
        ticket = generics.get_object_or_404(Ticket, pk=kwargs.get('pk'))
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        if hasattr(ticket, 'agent_response'):
            return Response(
                {'error': 'This ticket already has an agent response.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        agent_response = AgentResponse.objects.create(
            ticket=ticket,
            agent=request.user,
            response_text=serializer.validated_data['response_text'],
            action=serializer.validated_data['action'],
            category=serializer.validated_data['category'],
            priority=serializer.validated_data['priority'],
        )

        if ticket.status == 'open':
            ticket.status = 'in_progress'
            ticket.save()

        ticket.category = agent_response.category
        ticket.priority = agent_response.priority
        ticket.save()

        from .serializers import AgentResponseSerializer
        return Response(AgentResponseSerializer(agent_response).data, status=status.HTTP_201_CREATED)
