from rest_framework import viewsets, serializers
from rest_framework.permissions import IsAuthenticated
from .models import AgentProfile, AgentAvailability


class AgentAvailabilitySerializer(serializers.ModelSerializer):
    day_label = serializers.CharField(source='get_day_of_week_display', read_only=True)

    class Meta:
        model  = AgentAvailability
        fields = ['id', 'day_of_week', 'day_label', 'start_time', 'end_time', 'is_active']


class AgentProfileSerializer(serializers.ModelSerializer):
    full_name      = serializers.ReadOnlyField()
    availabilities = AgentAvailabilitySerializer(many=True, read_only=True)

    class Meta:
        model  = AgentProfile
        fields = ['id', 'full_name', 'zone', 'vehicle', 'phone_pro',
                  'availabilities', 'is_active']


class AgentProfileViewSet(viewsets.ReadOnlyModelViewSet):
    queryset         = AgentProfile.objects.filter(is_active=True).prefetch_related('availabilities', 'user')
    serializer_class = AgentProfileSerializer
    permission_classes = [IsAuthenticated]
