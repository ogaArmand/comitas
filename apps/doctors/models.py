from django.db import models
from django.conf import settings
import uuid


class Specialty(models.Model):
    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name        = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    icon        = models.CharField(max_length=50, blank=True, help_text='Nom icône ex: heart, brain...')
    is_active   = models.BooleanField(default=True)
    order       = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = 'Spécialité'
        verbose_name_plural = 'Spécialités'
        ordering = ['order', 'name']

    def __str__(self):
        return self.name


class DoctorProfile(models.Model):
    TELECONSULT = 'teleconsult'
    HOME_VISIT  = 'home_visit'
    BOTH        = 'both'
    CONSULT_TYPE_CHOICES = [
        (TELECONSULT, 'Téléconsultation uniquement'),
        (HOME_VISIT,  'Visite à domicile uniquement'),
        (BOTH,        'Téléconsultation & domicile'),
    ]
    # ── Type médecin ──────────────────────────────────────────────────────────
    LOCAL         = 'local'
    INTERNATIONAL = 'international'
    DOCTOR_TYPE_CHOICES = [
        (LOCAL,         'Médecin local'),
        (INTERNATIONAL, 'Médecin international'),
    ]
    doctor_type = models.CharField(
        max_length=20,
        choices=DOCTOR_TYPE_CHOICES,
        default=LOCAL,
        help_text='Local = Côte d\'Ivoire, International = hors pays'
    )
    country = models.CharField(
        max_length=100,
        blank=True,
        default='Côte d\'Ivoire',
        help_text='Pays d\'exercice du médecin'
    )
    
    id              = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user            = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='doctor_profile'
    )
    specialties     = models.ManyToManyField(Specialty, related_name='doctors', blank=True)
    consultation_types = models.CharField(
        max_length=20, choices=CONSULT_TYPE_CHOICES, default=BOTH
    )
    license_number  = models.CharField(max_length=50, blank=True, help_text='Numéro d\'ordre')
    bio             = models.TextField(blank=True)
    experience_years= models.PositiveIntegerField(default=0)
    consultation_fee= models.DecimalField(
        max_digits=10, decimal_places=2, default=15000,
        help_text='Tarif consultation en FCFA'
    )
    home_visit_fee  = models.DecimalField(
        max_digits=10, decimal_places=2, default=25000,
        help_text='Tarif visite à domicile en FCFA'
    )
    is_active       = models.BooleanField(default=True)
    created_at      = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Profil médecin'
        verbose_name_plural = 'Profils médecins'

    def __str__(self):
        return f"Dr. {self.user.full_name}"

    @property
    def full_name(self):
        return f"Dr. {self.user.full_name}"

    @property
    def specialties_list(self):
        return list(self.specialties.values_list('name', flat=True))

    def accepts_teleconsult(self):
        return self.consultation_types in [self.TELECONSULT, self.BOTH]

    def accepts_home_visit(self):
        return self.consultation_types in [self.HOME_VISIT, self.BOTH]


class DoctorAvailability(models.Model):
    """Plage horaire hebdomadaire d'un médecin — ex: Lundi 08h00 à 17h00"""
    MONDAY    = 0
    TUESDAY   = 1
    WEDNESDAY = 2
    THURSDAY  = 3
    FRIDAY    = 4
    SATURDAY  = 5
    SUNDAY    = 6
    DAY_CHOICES = [
        (MONDAY,    'Lundi'),
        (TUESDAY,   'Mardi'),
        (WEDNESDAY, 'Mercredi'),
        (THURSDAY,  'Jeudi'),
        (FRIDAY,    'Vendredi'),
        (SATURDAY,  'Samedi'),
        (SUNDAY,    'Dimanche'),
    ]

    id         = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    doctor     = models.ForeignKey(
        DoctorProfile, on_delete=models.CASCADE, related_name='availabilities'
    )
    day_of_week= models.PositiveSmallIntegerField(choices=DAY_CHOICES)
    start_time = models.TimeField(help_text='Heure de début ex: 08:00')
    end_time   = models.TimeField(help_text='Heure de fin ex: 17:00')
    slot_duration_minutes = models.PositiveIntegerField(
        default=30, help_text='Durée d\'un créneau en minutes'
    )
    is_active  = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Disponibilité médecin'
        verbose_name_plural = 'Disponibilités médecins'
        ordering = ['day_of_week', 'start_time']
        unique_together = ['doctor', 'day_of_week', 'start_time']

    def __str__(self):
        return f"{self.doctor} — {self.get_day_of_week_display()} {self.start_time:%H:%M}-{self.end_time:%H:%M}"

    def generate_slots(self, date):
        """Génère tous les créneaux pour une date donnée."""
        from datetime import datetime, timedelta
        slots = []
        current = datetime.combine(date, self.start_time)
        end     = datetime.combine(date, self.end_time)
        delta   = timedelta(minutes=self.slot_duration_minutes)
        while current + delta <= end:
            slots.append(current.time())
            current += delta
        return slots


class DoctorSlot(models.Model):
    """Créneau spécifique bloqué ou disponible pour un médecin à une date précise."""
    AVAILABLE = 'available'
    BOOKED    = 'booked'
    BLOCKED   = 'blocked'
    STATUS_CHOICES = [
        (AVAILABLE, 'Disponible'),
        (BOOKED,    'Réservé'),
        (BLOCKED,   'Bloqué'),
    ]

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    doctor      = models.ForeignKey(
        DoctorProfile, on_delete=models.CASCADE, related_name='slots'
    )
    date        = models.DateField()
    start_time  = models.TimeField()
    end_time    = models.TimeField()
    status      = models.CharField(max_length=20, choices=STATUS_CHOICES, default=AVAILABLE)
    appointment = models.OneToOneField(
        'appointments.Appointment', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='slot'
    )

    class Meta:
        verbose_name = 'Créneau médecin'
        verbose_name_plural = 'Créneaux médecins'
        ordering = ['date', 'start_time']
        unique_together = ['doctor', 'date', 'start_time']

    def __str__(self):
        return f"{self.doctor} — {self.date} {self.start_time:%H:%M}"
