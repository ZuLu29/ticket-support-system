import logging
from django.conf import settings

logger = logging.getLogger(__name__)


def send_email(to_email, subject, body):
    try:
        from sendgrid import SendGridAPIClient
        from sendgrid.helpers.mail import Mail

        message = Mail(
            from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'support@example.com'),
            to_emails=to_email,
            subject=subject,
            plain_text_content=body,
        )
        sg = SendGridAPIClient(settings.SENDGRID_API_KEY)
        response = sg.send(message)
        logger.info(f'Email sent to {to_email}: {response.status_code}')
        return response.status_code
    except ImportError:
        logger.warning('sendgrid package not available, logging email instead')
        logger.info(f'[EMAIL] To: {to_email}, Subject: {subject}, Body: {body}')
        return 202
    except Exception as e:
        logger.error(f'Failed to send email to {to_email}: {e}')
        raise


def send_ticket_confirmation_email(ticket):
    user = ticket.user
    subject = f'Ticket #{ticket.id} Confirmation'
    body = (
        f'Dear {user.email},\n\n'
        f'Thank you for submitting your ticket "{ticket.subject}".\n\n'
        f'Ticket ID: {ticket.id}\n'
        f'Subject: {ticket.subject}\n'
        f'Status: {ticket.status}\n\n'
        f'We will review your ticket and get back to you as soon as possible.\n\n'
        f'Best regards,\nSupport Team'
    )
    send_email(user.email, subject, body)


def send_status_change_email(ticket, new_status, agent_response_text=None):
    user = ticket.user
    if new_status == 'in_progress':
        subject = f'Ticket #{ticket.id} is Being Reviewed'
        body = (
            f'Dear {user.email},\n\n'
            f'Your ticket "{ticket.subject}" is now being reviewed by our support team.\n\n'
            f'Ticket ID: {ticket.id}\n'
            f'Status: In Progress\n\n'
            f'We will notify you when there is an update.\n\n'
            f'Best regards,\nSupport Team'
        )
    elif new_status == 'resolved':
        subject = f'Ticket #{ticket.id} Resolved'
        body = (
            f'Dear {user.email},\n\n'
            f'Your ticket "{ticket.subject}" has been resolved.\n\n'
            f'Ticket ID: {ticket.id}\n'
            f'Status: Resolved\n'
        )
        if agent_response_text:
            body += f'Response: {agent_response_text}\n\n'
        body += (
            f'If you have any further questions, please feel free to submit a new ticket.\n\n'
            f'Best regards,\nSupport Team'
        )
    else:
        return

    send_email(user.email, subject, body)
