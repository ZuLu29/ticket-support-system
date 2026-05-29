import pytest
import json
from unittest.mock import patch
from channels.testing import WebsocketCommunicator
from channels.layers import get_channel_layer
from channels.db import database_sync_to_async
from asgiref.sync import async_to_sync
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import AccessToken
from accounts.models import User
from tickets.models import Ticket, AIsuggestion
from tickets.consumers import TicketConsumer
from tickets.websocket_publisher import (
    publish_ticket_created, publish_ticket_updated, publish_ai_suggestion,
)

User = get_user_model()


def _get_token(user):
    return str(AccessToken.for_user(user))


def _create_user(email_suffix='1', role='user'):
    return User.objects.create_user(
        email=f'user{email_suffix}@test.com', username=f'user{email_suffix}',
        password='pass1234', role=role,
    )


@pytest.mark.django_db
class TestWebSocketConsumer:
    @pytest.mark.asyncio
    async def test_unauthenticated_connection_rejected(self):
        communicator = WebsocketCommunicator(TicketConsumer.as_asgi(), '/ws/tickets/')
        connected, _ = await communicator.connect()
        assert not connected

    @pytest.mark.asyncio
    async def test_authenticated_user_connects(self, settings):
        user = await database_sync_to_async(_create_user)('a1')
        token = _get_token(user)
        communicator = WebsocketCommunicator(
            TicketConsumer.as_asgi(),
            f'/ws/tickets/?token={token}',
        )
        connected, _ = await communicator.connect()
        assert connected
        response = await communicator.receive_json_from()
        assert response['type'] == 'initial_state'
        await communicator.disconnect()

    @pytest.mark.asyncio
    async def test_subscribe_to_ticket(self):
        user = await database_sync_to_async(_create_user)('a2')
        ticket = await database_sync_to_async(Ticket.objects.create)(
            user=user, subject='Test', description='Test'
        )
        token = _get_token(user)
        communicator = WebsocketCommunicator(
            TicketConsumer.as_asgi(),
            f'/ws/tickets/?token={token}',
        )
        connected, _ = await communicator.connect()
        assert connected
        await communicator.receive_json_from()

        await communicator.send_json_to({
            'action': 'subscribe_ticket',
            'ticket_id': str(ticket.id),
        })
        response = await communicator.receive_json_from()
        assert response['type'] == 'ticket.state'
        assert response['ticket']['id'] == str(ticket.id)

        await communicator.disconnect()


@pytest.mark.django_db
class TestWebSocketPublishing:
    def test_publish_ticket_created(self):
        user = _create_user('b1')
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test')
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_add)('agents_admins', 'test_channel_b1')

        publish_ticket_created(str(ticket.id))

        received = async_to_sync(channel_layer.receive)('test_channel_b1')
        assert received['type'] == 'ticket_created'

    def test_publish_ticket_updated(self):
        user = _create_user('b2')
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test')
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_add)('agents_admins', 'test_channel_b2')
        async_to_sync(channel_layer.group_add)(f'user_{user.id}', 'test_channel_b2_user')

        publish_ticket_updated(str(ticket.id))

        received = async_to_sync(channel_layer.receive)('test_channel_b2')
        assert received['type'] == 'ticket_updated'
        received_user = async_to_sync(channel_layer.receive)('test_channel_b2_user')
        assert received_user['type'] == 'ticket_updated'

    def test_publish_ai_suggestion(self):
        user = _create_user('b3')
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test')
        AIsuggestion.objects.create(
            ticket=ticket, category='bug', priority='high', reply_text='Fix it'
        )
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_add)(f'ticket_{ticket.id}', 'test_channel_b3')

        publish_ai_suggestion(str(ticket.id))

        received = async_to_sync(channel_layer.receive)('test_channel_b3')
        assert received['type'] == 'ai_suggestion'
