import logging
from celery import shared_task
from django.db import transaction

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=2, default_retry_delay=10)
def analyze_ticket_task(self, ticket_id):
    from .models import Ticket, AIsuggestion
    from .ai_service import analyze_ticket

    try:
        ticket = Ticket.objects.get(id=ticket_id)
    except Ticket.DoesNotExist:
        logger.error(f'Ticket {ticket_id} not found for AI analysis')
        return

    try:
        result = analyze_ticket(ticket.subject, ticket.description)

        with transaction.atomic():
            AIsuggestion.objects.create(
                ticket=ticket,
                category=result['category'],
                priority=result['priority'],
                reply_text=result['reply_text'],
            )

        from .websocket_publisher import publish_ai_suggestion
        publish_ai_suggestion(ticket_id)

        logger.info(f'AI analysis completed for ticket {ticket_id}')
    except Exception as exc:
        logger.error(f'AI analysis failed for ticket {ticket_id}: {exc}')
        try:
            self.retry(exc=exc)
        except Exception:
            logger.error(f'AI analysis exhausted retries for ticket {ticket_id}')


@shared_task(bind=True, max_retries=1, default_retry_delay=5)
def send_ticket_confirmation_task(self, ticket_id):
    from .models import Ticket
    from .notification_service import send_ticket_confirmation_email

    try:
        ticket = Ticket.objects.select_related('user').get(id=ticket_id)
        send_ticket_confirmation_email(ticket)
        logger.info(f'Confirmation email sent for ticket {ticket_id}')
    except Ticket.DoesNotExist:
        logger.error(f'Ticket {ticket_id} not found for confirmation email')
    except Exception as exc:
        logger.error(f'Failed to send confirmation email for ticket {ticket_id}: {exc}')
        try:
            self.retry(exc=exc)
        except Exception:
            logger.error(f'Confirmation email exhausted retries for ticket {ticket_id}')


@shared_task(bind=True, max_retries=1, default_retry_delay=5)
def send_status_change_notification_task(self, ticket_id, new_status):
    from .models import Ticket
    from .notification_service import send_status_change_email

    try:
        ticket = Ticket.objects.select_related('user').prefetch_related('agent_response').get(id=ticket_id)
        agent_response_text = getattr(ticket, 'agent_response', None)
        response_text = agent_response_text.response_text if agent_response_text else None
        send_status_change_email(ticket, new_status, response_text)
        logger.info(f'Status change email sent for ticket {ticket_id} -> {new_status}')
    except Ticket.DoesNotExist:
        logger.error(f'Ticket {ticket_id} not found for status change notification')
    except Exception as exc:
        logger.error(f'Failed to send status change email for ticket {ticket_id}: {exc}')
        try:
            self.retry(exc=exc)
        except Exception:
            logger.error(f'Status change email exhausted retries for ticket {ticket_id}')
