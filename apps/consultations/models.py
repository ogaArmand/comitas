from django.db import models
from django.conf import settings
import uuid


class VitalSigns(models.Model):
    id            = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    systolic_bp   = models.PositiveIntegerField(null=True, blank=True, help_text='Tension systolique mmHg')
    diastolic_bp  = models.PositiveIntegerField(null=True, blank=True, help_text='Tension diastolique mmHg')
    heart_rate    = models.PositiveIntegerField(null=True, blank=True, help_text='Frequence cardiaque bpm')
    spo2          = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    weight_kg     = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    height_cm     = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    temperature   = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    blood_glucose = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, help_text='Glycemie g/L')
    recorded_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Signes vitaux'
        verbose_name_plural = 'Signes vitaux'

    def __str__(self):
        return f"Signes vitaux du {self.recorded_at:%d/%m/%Y}"

    @property
    def bmi(self):
        if self.weight_kg and self.height_cm and self.height_cm > 0:
            h_m = float(self.height_cm) / 100
            return round(float(self.weight_kg) / (h_m ** 2), 1)
        return None

    @property
    def blood_pressure(self):
        if self.systolic_bp and self.diastolic_bp:
            return f"{self.systolic_bp}/{self.diastolic_bp}"
        return None


class Consultation(models.Model):
    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference   = models.CharField(max_length=25, unique=True, editable=False)
    patient     = models.ForeignKey(
        'patients.Patient', on_delete=models.CASCADE, related_name='consultations'
    )
    doctor      = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name='consultations_given'
    )
    appointment = models.OneToOneField(
        'appointments.Appointment', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='consultation'
    )
    vital_signs = models.OneToOneField(
        VitalSigns, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='consultation'
    )
    chief_complaint = models.TextField(help_text='Motif de consultation')
    clinical_notes  = models.TextField(blank=True)
    diagnosis       = models.TextField(blank=True)
    treatment_plan  = models.TextField(blank=True)
    consulted_at    = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Consultation'
        verbose_name_plural = 'Consultations'
        ordering = ['-consulted_at']

    def __str__(self):
        return f"{self.reference} - {self.patient}"

    def save(self, *args, **kwargs):
        if not self.reference:
            from datetime import date
            count = Consultation.objects.count() + 1
            self.reference = f"CONS-{date.today().year}-{count:04d}"
        super().save(*args, **kwargs)
