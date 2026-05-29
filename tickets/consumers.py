import json
import logging
import uuid
from datetime import datetime
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import AccessToken


class UUIDEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, uuid.UUID):
            return str(obj)
        if isinstance(obj, datetime):
            return obj.isoformat()
        return super().default(obj)

logger = logging.getLogger(__name__)

User = get_user_model()


class TicketConsumer(AsyncWebsocketConsumer):

    async def send_json(self, content, close=False):
        await super().send(text_data=json.dumps(content, cls=UUIDEncoder), close=close)

    async def connect(self):
        self.user = await self._authenticate()
        if self.user is None or not self.user.is_authenticated:
            await self.close()
            return

        self.ticket_groups = set()
        self.user_group = f'user_{self.user.id}'

        await self.channel_layer.group_add(self.user_group, self.channel_name)

        if self.user.role in ('agent', 'admin'):
            await self.channel_layer.group_add('agents_admins', self.channel_name)

        await self.accept()
        await self._send_initial_state()

    async def disconnect(self, close_code):
        if hasattr(self, 'user_group'):
            await self.channel_layer.group_discard(self.user_group, self.channel_name)
        if hasattr(self, 'user') and self.user and self.user.role in ('agent', 'admin'):
            await self.channel_layer.group_discard('agents_admins', self.channel_name)
        for group in getattr(self, 'ticket_groups', set()):
            await self.channel_layer.group_discard(group, self.channel_name)

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
            action = data.get('action')
            if action == 'subscribe_ticket':
                ticket_id = data.get('ticket_id')
                if ticket_id:
                    group = f'ticket_{ticket_id}'
                    await self.channel_layer.group_add(group, self.channel_name)
                    self.ticket_groups.add(group)
                    await self._send_ticket_state(ticket_id)
        except json.JSONDecodeError:
            pass

    async def ticket_created(self, event):
        await self.send_json({
            'type': 'ticket.created',
            'ticket': event['data'],
        })

    async def ticket_updated(self, event):
        await self.send_json({
            'type': 'ticket.update',
            'ticket': event['data'],
        })

    async def ai_suggestion(self, event):
        await self.send_json({
            'type': 'ai.suggestion',
            'ticket_id': event['ticket_id'],
            'suggestion': event['data'],
        })

    @database_sync_to_async
    def _authenticate(self):
        query_string = self.scope.get('query_string', b'').decode()
        params = dict(pair.split('=') for pair in query_string.split('&') if '=' in pair)
        token = params.get('token')
        if not token:
            return None
        try:
            access_token = AccessToken(token)
            return User.objects.get(id=access_token['user_id'])
        except Exception:
            return None

    async def _send_initial_state(self):
        from .models import Ticket
        from .serializers import TicketListSerializer
        if self.user.role in ('agent', 'admin'):
            tickets = await database_sync_to_async(
                lambda: list(Ticket.objects.all().order_by('-created_at')[:50])
            )()
        else:
            tickets = await database_sync_to_async(
                lambda: list(Ticket.objects.filter(user=self.user).order_by('-created_at')[:50])
            )()
        data = await database_sync_to_async(lambda: TicketListSerializer(tickets, many=True).data)()
        await self.send_json({
            'type': 'initial_state',
            'tickets': data,
        })

    async def _send_ticket_state(self, ticket_id):
        from .models import Ticket
        from .serializers import TicketDetailSerializer
        try:
            ticket = await database_sync_to_async(Ticket.objects.get)(id=ticket_id)
            data = await database_sync_to_async(lambda: TicketDetailSerializer(ticket).data)()
            await self.send_json({
                'type': 'ticket.state',
                'ticket': data,
            })
        except Ticket.DoesNotExist:
            pass
