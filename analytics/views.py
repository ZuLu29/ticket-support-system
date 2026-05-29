from rest_framework import generics, permissions, status
from rest_framework.response import Response
from django.db.models import Count, Avg, Q, F, ExpressionWrapper, FloatField
from django.db.models.functions import TruncDate
from django.utils import timezone
from datetime import timedelta
from tickets.models import Ticket, AgentResponse
from accounts.permissions import IsAdmin


class AnalyticsView(generics.GenericAPIView):
    permission_classes = (permissions.IsAuthenticated, IsAdmin)

    def get(self, request):
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')

        tickets = Ticket.objects.all()
        if start_date:
            tickets = tickets.filter(created_at__date__gte=start_date[:10])
        if end_date:
            tickets = tickets.filter(created_at__date__lte=end_date[:10])

        by_category = tickets.values('category').annotate(
            count=Count('id')
        ).order_by('category')

        by_status = tickets.values('status').annotate(
            count=Count('id')
        ).order_by('status')

        by_priority = tickets.values('priority').annotate(
            count=Count('id')
        ).order_by('priority')

        resolved_tickets = tickets.filter(status='resolved', resolved_at__isnull=False)
        avg_result = resolved_tickets.aggregate(
            avg_hours=Avg(
                ExpressionWrapper(
                    (F('resolved_at') - F('created_at')) / timedelta(hours=1),
                    output_field=FloatField(),
                )
            )
        )
        avg_resolution_hours = round(avg_result['avg_hours'], 2) if avg_result['avg_hours'] else 0

        thirty_days_ago = timezone.now() - timedelta(days=30)
        daily_counts = (
            tickets.filter(created_at__gte=thirty_days_ago)
            .annotate(date=TruncDate('created_at'))
            .values('date')
            .annotate(count=Count('id'))
            .order_by('date')
        )

        total_responses = AgentResponse.objects.count()
        accepted_responses = AgentResponse.objects.filter(action='accepted').count()
        acceptance_rate = round(
            (accepted_responses / total_responses * 100), 2
        ) if total_responses > 0 else 0

        return Response({
            'by_category': {item['category'] or 'unassigned': item['count'] for item in by_category},
            'by_status': {item['status']: item['count'] for item in by_status},
            'by_priority': {item['priority'] or 'unassigned': item['count'] for item in by_priority},
            'average_resolution_hours': avg_resolution_hours,
            'daily_counts': [
                {'date': item['date'].isoformat() if item['date'] else None, 'count': item['count']}
                for item in daily_counts
            ],
            'ai_acceptance_rate': acceptance_rate,
        })
