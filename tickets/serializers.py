from rest_framework import serializers
from .models import Ticket, AIsuggestion, AgentResponse, TicketStatusHistory


class AIsuggestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIsuggestion
        fields = '__all__'
        read_only_fields = ('id', 'ticket', 'created_at')


class AgentResponseSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentResponse
        fields = '__all__'
        read_only_fields = ('id', 'ticket', 'agent', 'created_at')


class TicketListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ('id', 'subject', 'status', 'category', 'priority', 'created_at', 'resolved_at')
        read_only_fields = ('id', 'created_at', 'resolved_at')


class TicketCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ('id', 'subject', 'description')
        read_only_fields = ('id',)
        extra_kwargs = {
            'subject': {'required': True, 'allow_blank': False, 'max_length': 255},
            'description': {'required': True, 'allow_blank': False, 'max_length': 5000},
        }

    def validate_subject(self, value):
        if not value.strip():
            raise serializers.ValidationError('Subject cannot be empty.')
        return value

    def validate_description(self, value):
        if not value.strip():
            raise serializers.ValidationError('Description cannot be empty.')
        return value


class TicketDetailSerializer(serializers.ModelSerializer):
    ai_suggestion = AIsuggestionSerializer(read_only=True, allow_null=True)
    agent_response = AgentResponseSerializer(read_only=True, allow_null=True)

    class Meta:
        model = Ticket
        fields = '__all__'
        read_only_fields = ('id', 'user', 'created_at', 'resolved_at', 'status_updated_at')


class TicketStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Ticket.STATUS_CHOICES)


class AgentResponseCreateSerializer(serializers.Serializer):
    response_text = serializers.CharField(required=True, allow_blank=False)
    action = serializers.ChoiceField(choices=AgentResponse.ACTION_CHOICES, required=True)
    category = serializers.ChoiceField(choices=Ticket.CATEGORY_CHOICES, required=True)
    priority = serializers.ChoiceField(choices=Ticket.PRIORITY_CHOICES, required=True)
