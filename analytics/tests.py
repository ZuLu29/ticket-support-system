import pytest
from rest_framework.test import APIClient
from rest_framework import status
from django.utils import timezone
from datetime import timedelta
from accounts.models import User
from tickets.models import Ticket, AgentResponse


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def admin_user():
    return User.objects.create_user(
        email='admin@test.com', username='admin', password='pass1234', role='admin'
    )


@pytest.fixture
def admin_client(api_client, admin_user):
    api_client.force_authenticate(user=admin_user)
    return api_client


@pytest.fixture
def user():
    return User.objects.create_user(
        email='user@test.com', username='user', password='pass1234', role='user'
    )


@pytest.mark.django_db
class TestAnalyticsAPI:
    def test_admin_can_access_analytics(self, admin_client):
        response = admin_client.get('/api/analytics/')
        assert response.status_code == status.HTTP_200_OK

    def test_non_admin_cannot_access(self, api_client, user):
        api_client.force_authenticate(user=user)
        response = api_client.get('/api/analytics/')
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_unauthenticated_cannot_access(self, api_client):
        response = api_client.get('/api/analytics/')
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_analytics_returns_all_metrics(self, admin_client, user):
        Ticket.objects.create(user=user, subject='Test', description='Test')
        response = admin_client.get('/api/analytics/')
        assert response.status_code == status.HTTP_200_OK
        assert 'by_category' in response.data
        assert 'by_status' in response.data
        assert 'by_priority' in response.data
        assert 'average_resolution_hours' in response.data
        assert 'daily_counts' in response.data
        assert 'ai_acceptance_rate' in response.data

    def test_analytics_counts(self, admin_client, user):
        Ticket.objects.create(user=user, subject='Bug report', description='Bug', category='bug', status='open')
        Ticket.objects.create(user=user, subject='Billing issue', description='Bill', category='billing', status='resolved',
                              resolved_at=timezone.now())
        response = admin_client.get('/api/analytics/')
        assert response.data['by_category']['bug'] == 1
        assert response.data['by_category']['billing'] == 1
        assert response.data['by_status']['open'] == 1
        assert response.data['by_status']['resolved'] == 1

    def test_analytics_date_filter_accepts_param(self, admin_client, user):
        Ticket.objects.create(user=user, subject='Test', description='Test')
        response = admin_client.get('/api/analytics/?start_date=2020-01-01')
        assert response.status_code == status.HTTP_200_OK

    def test_ai_acceptance_rate(self, admin_client, user, admin_user):
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test')
        agent = User.objects.create_user(email='agent@test.com', username='agent', password='pass1234', role='agent')
        AgentResponse.objects.create(
            ticket=ticket, agent=agent, response_text='OK',
            action='accepted', category='bug', priority='low',
        )
        ticket2 = Ticket.objects.create(user=user, subject='Test2', description='Test2')
        AgentResponse.objects.create(
            ticket=ticket2, agent=agent, response_text='Edited',
            action='edited', category='bug', priority='low',
        )
        response = admin_client.get('/api/analytics/')
        assert response.data['ai_acceptance_rate'] == 50.0
