# apps/analytics/models.py

import uuid
from django.db import models
from django.conf import settings


class PageVisit(models.Model):
    """Enregistre chaque visite de page — vitrine et plateforme."""

    # ── Type de page ──────────────────────────────────────────────────────────
    VITRINE   = 'vitrine'
    PLATFORM  = 'platform'
    PAGE_TYPE_CHOICES = [
        (VITRINE,  'Vitrine publique'),
        (PLATFORM, 'Plateforme'),
    ]

    id         = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    page_type  = models.CharField(max_length=20, choices=PAGE_TYPE_CHOICES, default=VITRINE)
    path       = models.CharField(max_length=500, db_index=True)
    method     = models.CharField(max_length=10, default='GET')

    # ── Visiteur ──────────────────────────────────────────────────────────────
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user       = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='page_visits',
    )
    user_agent = models.TextField(blank=True)
    referrer   = models.TextField(blank=True)

    # ── Géolocalisation (ipapi.co) ────────────────────────────────────────────
    country_code = models.CharField(max_length=5,  blank=True, db_index=True)
    country_name = models.CharField(max_length=100, blank=True)
    city         = models.CharField(max_length=100, blank=True)
    region       = models.CharField(max_length=100, blank=True)
    geo_resolved = models.BooleanField(default=False)

    # ── Session ───────────────────────────────────────────────────────────────
    session_key  = models.CharField(max_length=50, blank=True)
    is_bot       = models.BooleanField(default=False)

    visited_at   = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = 'Visite'
        verbose_name_plural = 'Visites'
        ordering = ['-visited_at']
        indexes = [
            models.Index(fields=['visited_at', 'page_type']),
            models.Index(fields=['country_code', 'visited_at']),
            models.Index(fields=['ip_address', 'visited_at']),
        ]

    def __str__(self):
        return f"{self.page_type} | {self.path} | {self.ip_address} | {self.visited_at:%d/%m/%Y %H:%M}"

    @property
    def is_authenticated_user(self):
        return self.user_id is not None
