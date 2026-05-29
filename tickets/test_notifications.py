import pytest
from unittest.mock import patch
from django.utils import timezone
from accounts.models import User
from tickets.models import Ticket, AgentResponse
from tickets.tasks import send_ticket_confirmation_task, send_status_change_notification_task


@pytest.mark.django_db
class TestTicketConfirmationTask:
    def test_sends_confirmation_email(self):
        user = User.objects.create_user(email='user@test.com', username='user', password='pass1234')
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test')

        with patch('tickets.notification_service.send_email') as mock_send:
            send_ticket_confirmation_task(str(ticket.id))
            mock_send.assert_called_once()
            args, _ = mock_send.call_args
            assert args[0] == 'user@test.com'
            assert 'Confirmation' in args[1]

    def test_logs_on_email_failure(self):
        user = User.objects.create_user(email='user@test.com', username='user', password='pass1234')
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test')

        with patch('tickets.notification_service.send_email', side_effect=Exception('SendGrid error')):
            with patch('tickets.tasks.logger') as mock_logger:
                send_ticket_confirmation_task(str(ticket.id))
                assert any(
                    'Failed' in call[0][0] or 'exhausted' in call[0][0]
                    for call in mock_logger.error.call_args_list
                )


@pytest.mark.django_db
class TestStatusChangeNotificationTask:
    def test_sends_in_progress_notification(self):
        user = User.objects.create_user(email='user@test.com', username='user', password='pass1234')
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test')

        with patch('tickets.notification_service.send_email') as mock_send:
            send_status_change_notification_task(str(ticket.id), 'in_progress')
            mock_send.assert_called_once()
            args, _ = mock_send.call_args
            assert args[0] == 'user@test.com'
            assert 'Being Reviewed' in args[1]

    def test_sends_resolved_notification_with_response_text(self):
        user = User.objects.create_user(email='user@test.com', username='user', password='pass1234')
        agent = User.objects.create_user(email='agent@test.com', username='agent', password='pass1234', role='agent')
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test', status='resolved', resolved_at=timezone.now())
        AgentResponse.objects.create(
            ticket=ticket, agent=agent, response_text='Here is the fix!',
            action='accepted', category='bug', priority='high',
        )

        with patch('tickets.notification_service.send_email') as mock_send:
            send_status_change_notification_task(str(ticket.id), 'resolved')
            mock_send.assert_called_once()
            args, _ = mock_send.call_args
            assert 'Here is the fix!' in args[2]

    def test_logs_on_email_failure(self):
        user = User.objects.create_user(email='user@test.com', username='user', password='pass1234')
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test')

        with patch('tickets.notification_service.send_email', side_effect=Exception('SendGrid error')):
            with patch('tickets.tasks.logger') as mock_logger:
                send_status_change_notification_task(str(ticket.id), 'resolved')
                assert any(
                    'Failed' in call[0][0] or 'exhausted' in call[0][0]
                    for call in mock_logger.error.call_args_list
                )
