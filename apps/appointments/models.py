from django.db import models
from django.conf import settings
import uuid


from django.db import models
from django.conf import settings
import uuid


class Appointment(models.Model):

    # ── Types de consultation ─────────────────────────────────────────────────
    TELECONSULT  = 'teleconsult'
    TELEEXAMEN   = 'teleexamen'
    TYPE_CHOICES = [
        (TELECONSULT, 'Téléconsultation'),
        (TELEEXAMEN,  'Téléexamen'),
    ]

    # ── Type de médecin ───────────────────────────────────────────────────────
    LOCAL         = 'local'
    INTERNATIONAL = 'international'
    DOCTOR_TYPE_CHOICES = [
        (LOCAL,         'Médecin local'),
        (INTERNATIONAL, 'Médecin international'),
    ]

    # ── Statuts ───────────────────────────────────────────────────────────────
    PENDING   = 'pending'
    CONFIRMED = 'confirmed'
    CANCELLED = 'cancelled'
    DONE      = 'done'
    STATUS_CHOICES = [
        (PENDING,   'En attente'),
        (CONFIRMED, 'Confirmé'),
        (CANCELLED, 'Annulé'),
        (DONE,      'Terminé'),
    ]

    id      = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # Patient (null au moment de la prise de RDV, créé à la confirmation)
    patient    = models.ForeignKey('patients.Patient', on_delete=models.SET_NULL,
                                   null=True, blank=True, related_name='appointments')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                   null=True, blank=True, related_name='appointments_created')

    # Spécialité demandée
    specialty  = models.ForeignKey('doctors.Specialty', on_delete=models.SET_NULL,
                                   null=True, blank=True, related_name='appointments')

    # Médecin attribué
    doctor         = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                       null=True, blank=True, related_name='appointments_as_doctor')
    doctor_profile = models.ForeignKey('doctors.DoctorProfile', on_delete=models.SET_NULL,
                                       null=True, blank=True, related_name='appointments')

    # Agent terrain attribué
    agent = models.ForeignKey('agents.AgentProfile', on_delete=models.SET_NULL,
                              null=True, blank=True, related_name='appointments')

    # Type de consultation et de médecin
    appt_type   = models.CharField(max_length=20, choices=TYPE_CHOICES)
    doctor_type = models.CharField(max_length=20, choices=DOCTOR_TYPE_CHOICES, default=LOCAL)
    # Lieu de consultation
    at_center         = models.BooleanField(default=False)  # True = au centre, False = chez le client
    patient_latitude  = models.DecimalField(max_digits=11, decimal_places=7, null=True, blank=True)
    patient_longitude = models.DecimalField(max_digits=11, decimal_places=7, null=True, blank=True)
    patient_address   = models.TextField(blank=True)  # nom du lieu saisi par le client
    
    status       = models.CharField(max_length=20, choices=STATUS_CHOICES, default=PENDING)

    scheduled_at = models.DateTimeField()
    duration_min = models.PositiveIntegerField(default=30)
    notes        = models.TextField(blank=True)

    # Lieu de consultation (GPS + nom libre)
    patient_latitude  = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    patient_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    patient_address   = models.TextField(blank=True)  # nom du lieu saisi par le client

    # Coût calculé automatiquement selon type de médecin
    consultation_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    # Attribution
    assigned_at = models.DateTimeField(null=True, blank=True)
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                    null=True, blank=True, related_name='appointments_assigned')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name        = 'Rendez-vous'
        verbose_name_plural = 'Rendez-vous'
        ordering            = ['scheduled_at']

    def __str__(self):
        patient_str = str(self.patient) if self.patient else "Sans patient"
        return f"RDV {patient_str} - {self.scheduled_at:%d/%m/%Y %H:%M}"

    @property
    def needs_assignment(self):
        return self.status == self.PENDING and self.doctor_profile is None

    def set_fee_from_config(self):
        from apps.config.models import PricingConfig
        config = PricingConfig.get_config()
        self.consultation_fee = config.calculate_fee(self.doctor_type, self.at_center)
        self.save()