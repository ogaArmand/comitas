from django.db import models
from django.conf import settings
import uuid


class Prescription(models.Model):
    id           = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference    = models.CharField(max_length=25, unique=True, editable=False)
    consultation = models.OneToOneField(
        'consultations.Consultation',
        on_delete=models.CASCADE,
        related_name='prescription',
    )
    doctor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='prescriptions_issued',
    )
    instructions = models.TextField(blank=True)
    valid_until  = models.DateField(null=True, blank=True)
    created_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Prescription'
        verbose_name_plural = 'Prescriptions'
        ordering = ['-created_at']

    def __str__(self):
        return self.reference

    def save(self, *args, **kwargs):
        if not self.reference:
            from datetime import date
            count = Prescription.objects.count() + 1
            self.reference = f"ORD-{date.today().year}-{count:04d}"
        super().save(*args, **kwargs)


class PrescriptionItem(models.Model):
    id           = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    prescription = models.ForeignKey(
        Prescription, on_delete=models.CASCADE, related_name='items'
    )
    medication   = models.CharField(max_length=200)
    dosage       = models.CharField(max_length=100)
    duration     = models.CharField(max_length=100)
    instructions = models.TextField(blank=True)
    order        = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order']
        verbose_name = 'Ligne de prescription'

    def __str__(self):
        return f"{self.medication} — {self.dosage}"
