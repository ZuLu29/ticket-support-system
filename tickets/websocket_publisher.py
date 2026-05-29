import logging
from channels.layers import get_channel_layer
from channels.db import database_sync_to_async
from asgiref.sync import async_to_sync

logger = logging.getLogger(__name__)


def publish_ticket_created(ticket_id):
    try:
        from .serializers import TicketListSerializer
        from .models import Ticket
        ticket = Ticket.objects.get(id=ticket_id)
        channel_layer = get_channel_layer()
        data = TicketListSerializer(ticket).data
        async_to_sync(channel_layer.group_send)(
            'agents_admins',
            {
                'type': 'ticket_created',
                'data': data,
            },
        )
    except Exception as e:
        logger.error(f'Failed to publish ticket.created event: {e}')


def publish_ticket_updated(ticket_id):
    try:
        from .serializers import TicketDetailSerializer
        from .models import Ticket
        ticket = Ticket.objects.get(id=ticket_id)
        channel_layer = get_channel_layer()
        data = TicketDetailSerializer(ticket).data
        async_to_sync(channel_layer.group_send)(
            'agents_admins',
            {
                'type': 'ticket_updated',
                'data': data,
            },
        )
        user_group = f'user_{ticket.user_id}'
        async_to_sync(channel_layer.group_send)(
            user_group,
            {
                'type': 'ticket_updated',
                'data': data,
            },
        )
    except Exception as e:
        logger.error(f'Failed to publish ticket.update event: {e}')


def publish_ai_suggestion(ticket_id):
    try:
        from .serializers import AIsuggestionSerializer
        from .models import AIsuggestion
        suggestion = AIsuggestion.objects.get(ticket_id=ticket_id)
        channel_layer = get_channel_layer()
        data = AIsuggestionSerializer(suggestion).data
        group = f'ticket_{ticket_id}'
        async_to_sync(channel_layer.group_send)(
            group,
            {
                'type': 'ai_suggestion',
                'ticket_id': str(ticket_id),
                'data': data,
            },
        )
    except AIsuggestion.DoesNotExist:
        pass
    except Exception as e:
        logger.error(f'Failed to publish ai.suggestion event: {e}')
