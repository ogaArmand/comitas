"""
Tâches Celery pour les notifications automatiques.
À planifier avec Celery Beat.
"""
from celery import shared_task
import logging

logger = logging.getLogger(__name__)


@shared_task
def send_appointment_reminders():
    """
    Envoie des rappels 24h avant chaque RDV confirmé.
    À planifier toutes les heures avec Celery Beat.
    """
    from datetime import datetime, timedelta
    from django.utils import timezone
    from apps.appointments.models import Appointment
    from apps.notifications.firebase import notify_appointment_reminder

    now      = timezone.now()
    in_24h   = now + timedelta(hours=24)
    in_25h   = now + timedelta(hours=25)

    # RDV dans les prochaines 24-25h
    appointments = Appointment.objects.filter(
        status=Appointment.CONFIRMED,
        scheduled_at__gte=in_24h,
        scheduled_at__lt=in_25h,
    ).select_related('patient', 'patient__user')

    count = 0
    for appt in appointments:
        try:
            notify_appointment_reminder(appt)
            count += 1
        except Exception as e:
            logger.error(f"Erreur rappel RDV {appt.pk}: {e}")

    logger.info(f"Rappels envoyés: {count}")
    return count


@shared_task
def send_push_notification_task(user_id, title, body, data=None, notif_type='general'):
    """Tâche asynchrone pour envoyer une notification push."""
    from apps.accounts.models import User
    from apps.notifications.firebase import send_push_notification
    try:
        user = User.objects.get(pk=user_id)
        send_push_notification(user, title, body, data, notif_type)
    except Exception as e:
        logger.error(f"Erreur notification async: {e}")
