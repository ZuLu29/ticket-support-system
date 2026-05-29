import pytest
from rest_framework.test import APIClient
from rest_framework import status
from django.utils import timezone
from accounts.models import User
from .models import Ticket, AgentResponse, TicketStatusHistory


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def user():
    return User.objects.create_user(
        email='user@test.com', username='user', password='pass1234', role='user'
    )


@pytest.fixture
def agent():
    return User.objects.create_user(
        email='agent@test.com', username='agent', password='pass1234', role='agent'
    )


@pytest.fixture
def admin_user():
    return User.objects.create_user(
        email='admin@test.com', username='admin', password='pass1234', role='admin'
    )


@pytest.fixture
def auth_client(api_client, user):
    api_client.force_authenticate(user=user)
    return api_client


@pytest.fixture
def agent_client(api_client, agent):
    api_client.force_authenticate(user=agent)
    return api_client


@pytest.fixture
def admin_client(api_client, admin_user):
    api_client.force_authenticate(user=admin_user)
    return api_client


@pytest.mark.django_db
class TestTicketCreation:
    def test_create_ticket_success(self, auth_client):
        response = auth_client.post('/api/tickets/', {
            'subject': 'Test subject',
            'description': 'Test description',
        })
        assert response.status_code == status.HTTP_201_CREATED
        assert 'id' in response.data
        ticket = Ticket.objects.get(id=response.data['id'])
        assert ticket.status == 'open'
        assert ticket.subject == 'Test subject'

    def test_create_ticket_empty_subject(self, auth_client):
        response = auth_client.post('/api/tickets/', {
            'subject': '',
            'description': 'Test description',
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_create_ticket_empty_description(self, auth_client):
        response = auth_client.post('/api/tickets/', {
            'subject': 'Test subject',
            'description': '',
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_create_ticket_subject_too_long(self, auth_client):
        response = auth_client.post('/api/tickets/', {
            'subject': 'x' * 256,
            'description': 'Test description',
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_create_ticket_description_too_long(self, auth_client):
        response = auth_client.post('/api/tickets/', {
            'subject': 'Test subject',
            'description': 'x' * 5001,
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_unauthenticated_cannot_create(self, api_client):
        response = api_client.post('/api/tickets/', {
            'subject': 'Test',
            'description': 'Test',
        })
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
class TestTicketListing:
    def test_user_sees_only_own_tickets(self, auth_client, user):
        Ticket.objects.create(user=user, subject='Mine', description='Test')
        other_user = User.objects.create_user(email='other@test.com', username='other', password='pass1234')
        Ticket.objects.create(user=other_user, subject='Theirs', description='Test')
        response = auth_client.get('/api/tickets/')
        assert response.status_code == status.HTTP_200_OK
        subjects = [t['subject'] for t in response.data]
        assert 'Theirs' not in subjects
        assert 'Mine' in subjects

    def test_agent_sees_all_tickets(self, agent_client, agent, user):
        Ticket.objects.create(user=user, subject='User ticket', description='Test')
        Ticket.objects.create(user=agent, subject='Agent ticket', description='Test')
        response = agent_client.get('/api/tickets/')
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) >= 2

    def test_unauthenticated_cannot_list(self, api_client):
        response = api_client.get('/api/tickets/')
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
class TestTicketDetail:
    def test_ticket_detail_contains_all_fields(self, auth_client, user):
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test desc')
        response = auth_client.get(f'/api/tickets/{ticket.id}/')
        assert response.status_code == status.HTTP_200_OK
        assert response.data['subject'] == 'Test'
        assert response.data['description'] == 'Test desc'
        assert response.data['status'] == 'open'
        assert response.data['ai_suggestion'] is None

    def test_user_cannot_see_others_ticket(self, auth_client):
        other_user = User.objects.create_user(email='other@test.com', username='other', password='pass1234')
        ticket = Ticket.objects.create(user=other_user, subject='Secret', description='Test')
        response = auth_client.get(f'/api/tickets/{ticket.id}/')
        assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
class TestTicketStatusTransitions:
    def test_open_to_in_progress(self, agent_client, user, agent):
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test')
        response = agent_client.patch(f'/api/tickets/{ticket.id}/status/', {'status': 'in_progress'})
        assert response.status_code == status.HTTP_200_OK
        ticket.refresh_from_db()
        assert ticket.status == 'in_progress'

    def test_in_progress_to_resolved(self, agent_client, user, agent):
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test', status='in_progress')
        response = agent_client.patch(f'/api/tickets/{ticket.id}/status/', {'status': 'resolved'})
        assert response.status_code == status.HTTP_200_OK
        ticket.refresh_from_db()
        assert ticket.status == 'resolved'
        assert ticket.resolved_at is not None

    def test_invalid_transition_returns_error(self, agent_client, user, agent):
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test')
        response = agent_client.patch(f'/api/tickets/{ticket.id}/status/', {'status': 'resolved'})
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_admin_can_reopen_resolved(self, admin_client, user, admin_user):
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test', status='resolved', resolved_at=timezone.now())
        response = admin_client.patch(f'/api/tickets/{ticket.id}/status/', {'status': 'open'})
        assert response.status_code == status.HTTP_200_OK
        ticket.refresh_from_db()
        assert ticket.status == 'open'

    def test_agent_cannot_reopen_resolved(self, agent_client, user, agent):
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test', status='resolved', resolved_at=timezone.now())
        response = agent_client.patch(f'/api/tickets/{ticket.id}/status/', {'status': 'open'})
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_status_history_created(self, agent_client, user, agent):
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test')
        agent_client.patch(f'/api/tickets/{ticket.id}/status/', {'status': 'in_progress'})
        assert TicketStatusHistory.objects.filter(ticket=ticket).count() == 1
        history = TicketStatusHistory.objects.first()
        assert history.old_status == 'open'
        assert history.new_status == 'in_progress'


@pytest.mark.django_db
class TestAgentResponse:
    def test_agent_can_submit_response(self, agent_client, user, agent):
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test')
        response = agent_client.post(f'/api/tickets/{ticket.id}/response/', {
            'response_text': 'Thank you for your report.',
            'action': 'accepted',
            'category': 'bug',
            'priority': 'high',
        })
        assert response.status_code == status.HTTP_201_CREATED
        ticket.refresh_from_db()
        assert ticket.status == 'in_progress'

    def test_user_cannot_submit_response(self, auth_client, user):
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test')
        response = auth_client.post(f'/api/tickets/{ticket.id}/response/', {
            'response_text': 'Test',
            'action': 'accepted',
            'category': 'bug',
            'priority': 'high',
        })
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_response_updates_ticket_category_and_priority(self, agent_client, user, agent):
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test')
        agent_client.post(f'/api/tickets/{ticket.id}/response/', {
            'response_text': 'Resolved.',
            'action': 'edited',
            'category': 'billing',
            'priority': 'urgent',
        })
        ticket.refresh_from_db()
        assert ticket.category == 'billing'
        assert ticket.priority == 'urgent'

    def test_duplicate_response_rejected(self, agent_client, user, agent):
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test')
        AgentResponse.objects.create(
            ticket=ticket, agent=agent, response_text='First',
            action='accepted', category='bug', priority='low',
        )
        response = agent_client.post(f'/api/tickets/{ticket.id}/response/', {
            'response_text': 'Second',
            'action': 'accepted',
            'category': 'bug',
            'priority': 'low',
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestAuthAndPermissions:
    def test_unauthenticated_gets_401(self, api_client):
        response = api_client.get('/api/tickets/')
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_user_gets_403_on_agent_endpoint(self, auth_client, user):
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test')
        response = auth_client.patch(f'/api/tickets/{ticket.id}/status/', {'status': 'in_progress'})
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_register_assigns_user_role(self, api_client):
        response = api_client.post('/api/auth/register/', {
            'email': 'newuser@test.com',
            'password': 'strongpass123',
            'username': 'newuser',
        })
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data['role'] == 'user'
