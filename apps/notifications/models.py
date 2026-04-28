from django.db import models
from django.conf import settings
import uuid


class Notification(models.Model):
    APPT_CONFIRMED = 'appt_confirmed'
    APPT_ASSIGNED  = 'appt_assigned'
    INVOICE_ISSUED = 'invoice_issued'
    APPT_REMINDER  = 'appt_reminder'
    GENERAL        = 'general'
    TYPE_CHOICES = [
        (APPT_CONFIRMED, 'RDV confirmé'),
        (APPT_ASSIGNED,  'Médecin attribué'),
        (INVOICE_ISSUED, 'Facture émise'),
        (APPT_REMINDER,  'Rappel RDV'),
        (GENERAL,        'Général'),
    ]

    id         = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                   related_name='notifications')
    title      = models.CharField(max_length=200)
    message    = models.TextField()
    notif_type = models.CharField(max_length=30, choices=TYPE_CHOICES, default=GENERAL)
    is_read    = models.BooleanField(default=False)
    link       = models.CharField(max_length=200, blank=True)
    data       = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Notification'
        verbose_name_plural = 'Notifications'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.notif_type} — {self.user}"


class FCMToken(models.Model):
    """Token Firebase Cloud Messaging par utilisateur/appareil."""
    id         = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                   related_name='fcm_tokens')
    token      = models.TextField(unique=True)
    device     = models.CharField(max_length=100, blank=True)
    is_active  = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Token FCM'
        verbose_name_plural = 'Tokens FCM'

    def __str__(self):
        return f"FCM {self.user} — {self.token[:20]}..."
