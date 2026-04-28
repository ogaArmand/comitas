from django.db import models
from django.conf import settings
import uuid



class AgentTracking(models.Model):

    # ── Statuts de mission ────────────────────────────────────────────────────
    STATUS_IDLE        = 'idle'
    STATUS_EN_ROUTE    = 'en_route'
    STATUS_ARRIVED     = 'arrived'
    STATUS_INTERVENING = 'intervening'
    STATUS_RETURNING   = 'returning'
    STATUS_DONE        = 'done'
    MISSION_STATUS_CHOICES = [
        (STATUS_IDLE,        'En attente'),
        (STATUS_EN_ROUTE,    'En déplacement aller'),
        (STATUS_ARRIVED,     'Arrivé chez le client'),
        (STATUS_INTERVENING, 'En intervention'),
        (STATUS_RETURNING,   'En déplacement retour'),
        (STATUS_DONE,        'Mission terminée'),
    ]

    # ── Types d'alerte ────────────────────────────────────────────────────────
    ALERT_NONE    = 'none'
    ALERT_URGENCY = 'urgency'
    ALERT_DANGER  = 'danger'
    ALERT_CHOICES = [
        (ALERT_NONE,    'Aucune'),
        (ALERT_URGENCY, 'Urgence médicale'),
        (ALERT_DANGER,  'Danger / Sécurité'),
    ]

    id          = models.UUIDField(primary_key=True,
                                   default=uuid.uuid4, editable=False)
    appointment = models.OneToOneField(
        'appointments.Appointment', on_delete=models.CASCADE,
        related_name='tracking'
    )
    agent = models.ForeignKey(
        'agents.AgentProfile', on_delete=models.CASCADE,
        related_name='trackings'
    )

    # Partage GPS actif ou non
    is_active = models.BooleanField(default=False)

    # Position de l'agent
    agent_latitude  = models.DecimalField(
        max_digits=11, decimal_places=7, null=True, blank=True)
    agent_longitude = models.DecimalField(
        max_digits=11, decimal_places=7, null=True, blank=True)

    # Statut de la mission
    mission_status = models.CharField(
        max_length=20,
        choices=MISSION_STATUS_CHOICES,
        default=STATUS_IDLE,
    )

    # Alerte
    alert_type    = models.CharField(
        max_length=20,
        choices=ALERT_CHOICES,
        default=ALERT_NONE,
    )
    alert_message = models.TextField(blank=True)
    alert_at      = models.DateTimeField(null=True, blank=True)

    # ETA calculé côté serveur (minutes)
    eta_minutes = models.PositiveIntegerField(null=True, blank=True)

    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name        = 'Suivi agent'
        verbose_name_plural = 'Suivis agents'

    def __str__(self):
        return f"Tracking {self.agent} → RDV {self.appointment_id}"

    @property
    def has_alert(self):
        return self.alert_type != self.ALERT_NONE