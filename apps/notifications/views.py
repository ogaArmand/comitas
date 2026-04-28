from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import Notification, FCMToken
from .serializers import NotificationSerializer


class NotificationViewSet(viewsets.ModelViewSet):
    serializer_class   = NotificationSerializer
    permission_classes = [IsAuthenticated]
    http_method_names  = ['get', 'patch', 'delete']

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)

    @action(detail=False, methods=['post'])
    def mark_all_read(self, request):
        self.get_queryset().update(is_read=True)
        return Response({'detail': 'Toutes les notifications marquées comme lues.'})

    @action(detail=True, methods=['patch'])
    def read(self, request, pk=None):
        notif = self.get_object()
        notif.is_read = True
        notif.save()
        return Response(NotificationSerializer(notif).data)

    @action(detail=False, methods=['get'])
    def unread_count(self, request):
        count = self.get_queryset().filter(is_read=False).count()
        return Response({'unread': count})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def register_fcm_token(request):
    """Enregistrer ou mettre à jour le token FCM d'un appareil."""
    token  = request.data.get('token')
    device = request.data.get('device', '')

    if not token:
        return Response({'detail': 'Token requis.'}, status=status.HTTP_400_BAD_REQUEST)

    FCMToken.objects.update_or_create(
        token=token,
        defaults={
            'user':      request.user,
            'device':    device,
            'is_active': True,
        }
    )
    return Response({'detail': 'Token FCM enregistré.'})
