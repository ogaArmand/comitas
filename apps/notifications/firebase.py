"""
Service d'envoi de notifications push via Firebase Cloud Messaging (FCM).
Utilise l'API HTTP v1 de Firebase.
"""
import json
import logging
import requests
from django.conf import settings

logger = logging.getLogger(__name__)


def send_push_notification(user, title, body, data=None, notif_type='general'):
    """
    Envoie une notification push à tous les appareils d'un utilisateur.
    Sauvegarde aussi la notification en base.
    """
    from apps.notifications.models import Notification, FCMToken

    # Sauvegarder en base
    Notification.objects.create(
        user=user, title=title, message=body,
        notif_type=notif_type, data=data or {}
    )

    # Récupérer les tokens FCM actifs
    tokens = FCMToken.objects.filter(user=user, is_active=True).values_list('token', flat=True)
    if not tokens:
        return

    # Clé serveur Firebase (à configurer dans settings.py)
    server_key = getattr(settings, 'FIREBASE_SERVER_KEY', None)
    if not server_key:
        logger.warning("FIREBASE_SERVER_KEY non configurée — notifications push désactivées")
        return

    # Envoyer à chaque token
    invalid_tokens = []
    for token in tokens:
        payload = {
            'to': token,
            'notification': {
                'title': title,
                'body':  body,
                'sound': 'default',
            },
            'data': {
                **(data or {}),
                'notif_type': notif_type,
                'click_action': 'FLUTTER_NOTIFICATION_CLICK',
            },
            'priority': 'high',
        }
        try:
            res = requests.post(
                'https://fcm.googleapis.com/fcm/send',
                headers={
                    'Authorization': f'key={server_key}',
                    'Content-Type':  'application/json',
                },
                data=json.dumps(payload),
                timeout=10,
            )
            result = res.json()
            if result.get('failure') == 1:
                error = result.get('results', [{}])[0].get('error', '')
                if error in ('NotRegistered', 'InvalidRegistration'):
                    invalid_tokens.append(token)
        except Exception as e:
            logger.error(f"Erreur envoi FCM: {e}")

    # Désactiver les tokens invalides
    if invalid_tokens:
        FCMToken.objects.filter(token__in=invalid_tokens).update(is_active=False)


def notify_appointment_confirmed(appointment):
    """RDV confirmé par le gérant."""
    if not hasattr(appointment.patient, 'user'):
        return
    send_push_notification(
        user=appointment.patient.user,
        title='Rendez-vous confirmé ✅',
        body=f'Votre RDV du {appointment.scheduled_at.strftime("%d/%m/%Y à %H:%M")} est confirmé.',
        data={'route': f'/appointments', 'appt_id': str(appointment.pk)},
        notif_type='appt_confirmed',
    )


def notify_doctor_assigned(appointment):
    """Médecin attribué à un RDV."""
    if not hasattr(appointment.patient, 'user'):
        return
    doctor_name = appointment.doctor_profile.full_name if appointment.doctor_profile else 'Un médecin'
    send_push_notification(
        user=appointment.patient.user,
        title='Médecin attribué 👨‍⚕️',
        body=f'{doctor_name} prendra en charge votre RDV du {appointment.scheduled_at.strftime("%d/%m/%Y")}.',
        data={'route': f'/appointments', 'appt_id': str(appointment.pk)},
        notif_type='appt_assigned',
    )


def notify_invoice_issued(invoice):
    """Facture émise au patient."""
    if not hasattr(invoice.patient, 'user'):
        return
    send_push_notification(
        user=invoice.patient.user,
        title='Nouvelle facture 🧾',
        body=f'Une facture de {invoice.total} FCFA a été émise. Référence : {invoice.reference}.',
        data={'route': f'/invoices/{invoice.pk}', 'invoice_id': str(invoice.pk)},
        notif_type='invoice_issued',
    )


def notify_appointment_reminder(appointment):
    """Rappel 24h avant le RDV."""
    if not hasattr(appointment.patient, 'user'):
        return
    send_push_notification(
        user=appointment.patient.user,
        title='Rappel RDV ⏰',
        body=f'Vous avez un rendez-vous demain à {appointment.scheduled_at.strftime("%H:%M")}. N\'oubliez pas !',
        data={'route': f'/appointments', 'appt_id': str(appointment.pk)},
        notif_type='appt_reminder',
    )
