from django.db import models
from django.conf import settings
import uuid


class AgentProfile(models.Model):
    id         = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user       = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='agent_profile'
    )
    zone       = models.CharField(max_length=200, blank=True)
    communes   = models.TextField(blank=True, help_text='Communes couvertes (virgule)')
    phone_pro  = models.CharField(max_length=20, blank=True)
    is_active  = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Agent terrain'
        verbose_name_plural = 'Agents terrain'

    def __str__(self):
        return f"Agent {self.user.full_name}"

    @property
    def full_name(self):
        return self.user.full_name

    @property
    def communes_list(self):
        return [c.strip() for c in self.communes.split(',') if c.strip()]


class AgentAvailability(models.Model):
    DAY_CHOICES = [
        (0, 'Lundi'), (1, 'Mardi'), (2, 'Mercredi'), (3, 'Jeudi'),
        (4, 'Vendredi'), (5, 'Samedi'), (6, 'Dimanche'),
    ]
    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agent       = models.ForeignKey(AgentProfile, on_delete=models.CASCADE, related_name='availabilities')
    day_of_week = models.PositiveSmallIntegerField(choices=DAY_CHOICES)
    start_time  = models.TimeField()
    end_time    = models.TimeField()
    is_active   = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Disponibilite agent'
        verbose_name_plural = 'Disponibilites agents'
        ordering = ['day_of_week', 'start_time']
        unique_together = ['agent', 'day_of_week', 'start_time']

    def __str__(self):
        return f"{self.agent} - {self.get_day_of_week_display()}"
