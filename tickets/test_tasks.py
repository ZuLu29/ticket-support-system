import pytest
from unittest.mock import patch
from django.test import override_settings
from accounts.models import User
from tickets.models import Ticket, AIsuggestion
from tickets.tasks import analyze_ticket_task
from tickets.ai_service import _fallback_analysis


@pytest.mark.django_db
class TestAIAnalysisTask:
    def test_task_creates_ai_suggestion(self):
        user = User.objects.create_user(email='test@test.com', username='test', password='pass1234')
        ticket = Ticket.objects.create(user=user, subject='Login error', description='Cannot log in')
        analyze_ticket_task(str(ticket.id))

        assert AIsuggestion.objects.filter(ticket=ticket).exists()
        suggestion = AIsuggestion.objects.get(ticket=ticket)
        assert suggestion.category in ('bug', 'billing', 'technical', 'general')
        assert suggestion.priority in ('low', 'medium', 'high', 'urgent')
        assert len(suggestion.reply_text) <= 2000

    def test_task_handles_api_failure_gracefully(self):
        user = User.objects.create_user(email='test@test.com', username='test', password='pass1234')
        ticket = Ticket.objects.create(user=user, subject='Test', description='Test')

        with patch('tickets.ai_service.analyze_ticket', side_effect=Exception('API Error')):
            analyze_ticket_task(str(ticket.id))

        assert not AIsuggestion.objects.filter(ticket=ticket).exists()

    def test_task_ticket_not_found_does_not_error(self):
        analyze_ticket_task('00000000-0000-0000-0000-000000000000')


@pytest.mark.django_db
class TestFallbackAnalysis:
    def test_bug_category_detection(self):
        result = _fallback_analysis('Bug report', 'Error when submitting')
        assert result['category'] == 'bug'

    def test_billing_category_detection(self):
        result = _fallback_analysis('Billing question', 'Invoice issue')
        assert result['category'] == 'billing'

    def test_technical_category_detection(self):
        result = _fallback_analysis('Login problem', 'Cannot access account')
        assert result['category'] == 'technical'

    def test_general_category_detection(self):
        result = _fallback_analysis('Hello', 'Just a question')
        assert result['category'] == 'general'

    def test_urgent_priority_detection(self):
        result = _fallback_analysis('Urgent: system down', 'Critical issue')
        assert result['priority'] == 'urgent'

    def test_low_priority_detection(self):
        result = _fallback_analysis('Minor suggestion', 'Nice to have feature')
        assert result['priority'] == 'low'

    def test_reply_text_length_limited(self):
        result = _fallback_analysis('Test', 'x' * 5000)
        assert len(result['reply_text']) <= 2000

    def test_reply_text_contains_subject(self):
        result = _fallback_analysis('My Custom Subject', 'Description here')
        assert 'My Custom Subject' in result['reply_text']
