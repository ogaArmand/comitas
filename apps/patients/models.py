from django.db import models
from django.conf import settings
from phonenumber_field.modelfields import PhoneNumberField
import uuid


class Patient(models.Model):
    MALE   = 'M'
    FEMALE = 'F'
    OTHER  = 'O'
    GENDER_CHOICES = [(MALE, 'Masculin'), (FEMALE, 'Féminin'), (OTHER, 'Autre')]

    id           = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user         = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='patient_profile', null=True, blank=True
    )
    # Référence lisible ex: PAT-00142
    reference    = models.CharField(max_length=20, unique=True, editable=False)

    # Identité
    first_name   = models.CharField(max_length=100)
    last_name    = models.CharField(max_length=100)
    date_of_birth= models.DateField()
    gender       = models.CharField(max_length=1, choices=GENDER_CHOICES)
    phone        = PhoneNumberField()
    email        = models.EmailField(blank=True)

    # Localisation
    address      = models.TextField(blank=True)
    commune      = models.CharField(max_length=100, blank=True)
    city         = models.CharField(max_length=100, default='Abidjan')
    latitude     = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude    = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    # Médical
    blood_type       = models.CharField(max_length=5, blank=True)
    allergies        = models.TextField(blank=True)
    chronic_diseases = models.TextField(blank=True)
    emergency_contact_name  = models.CharField(max_length=200, blank=True)
    emergency_contact_phone = PhoneNumberField(blank=True)

    # Meta
    is_active  = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name='patients_created'
    )

    class Meta:
        verbose_name = 'Patient'
        verbose_name_plural = 'Patients'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.full_name} ({self.reference})"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    @property
    def age(self):
        from datetime import date
        today = date.today()
        dob = self.date_of_birth
        return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))

    def save(self, *args, **kwargs):
        if not self.reference:
            last = Patient.objects.order_by('-created_at').first()
            num = int(last.reference.split('-')[1]) + 1 if last else 1
            self.reference = f"PAT-{num:05d}"
        super().save(*args, **kwargs)
