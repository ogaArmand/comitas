from django.db import models
import uuid


class PricingConfig(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # Tarifs selon type de médecin
    local_fee         = models.DecimalField(max_digits=10, decimal_places=2, default=12000)
    international_fee = models.DecimalField(max_digits=10, decimal_places=2, default=25000)

    # Frais de déplacement (si lieu != centre)
    travel_fee        = models.DecimalField(max_digits=10, decimal_places=2, default=5000)

    # Frais annexes
    dossier_fee      = models.DecimalField(max_digits=10, decimal_places=2, default=3000)
    prescription_fee = models.DecimalField(max_digits=10, decimal_places=2, default=2000)
    vitals_fee       = models.DecimalField(max_digits=10, decimal_places=2, default=5000)

    # TVA
    tax_rate         = models.DecimalField(max_digits=4, decimal_places=2, default=18.00)

    # Infos entreprise
    company_name     = models.CharField(max_length=200, default='Comitas e-Health')
    company_address  = models.TextField(blank=True, default='Abidjan, Cote d\'Ivoire')
    company_phone    = models.CharField(max_length=50, blank=True)
    company_email    = models.EmailField(blank=True)
    company_tax_id   = models.CharField(max_length=100, blank=True, default='CI-2024-TF-08821')
    company_rccm     = models.CharField(max_length=100, blank=True)
    updated_by       = models.CharField(max_length=200, blank=True)
    updated_at       = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Configuration tarifs'

    def __str__(self):
        return 'Configuration tarifs'

    @classmethod
    def get_config(cls):
        obj = cls.objects.first()
        if not obj:
            obj = cls.objects.create()
        return obj

    def calculate_fee(self, doctor_type, at_center):
        """
        doctor_type : 'local' ou 'international'
        at_center   : True si consultation au centre, False si chez le client
        """
        base = float(self.local_fee) if doctor_type == 'local' else float(self.international_fee)
        travel = 0 if at_center else float(self.travel_fee)
        return base + travel




class VitrineConfig(models.Model):
    """
    Configuration unique de la page vitrine.
    Une seule instance — utiliser get_config() pour y accéder.
    """

    # ── Hero ──────────────────────────────────────────────────────────────────
    hero_eyebrow    = models.CharField(max_length=100, default='Télémédecine Premium — Côte d\'Ivoire',
                                       verbose_name='Badge hero (eyebrow)')
    hero_title_1    = models.CharField(max_length=80,  default='La santé,',
                                       verbose_name='Titre ligne 1')
    hero_title_2    = models.CharField(max_length=80,  default='plus noble',
                                       verbose_name='Titre ligne 2 (italique)')
    hero_title_3    = models.CharField(max_length=80,  default='plus connectée.',
                                       verbose_name='Titre ligne 3 (souligné)')
    hero_description = models.TextField(
        default='Comitas e-Health réunit télémédecine, coordination médicale et services de santé '
                'dans une plateforme élégante, rassurante et pensée pour une expérience haut de gamme '
                'en Côte d\'Ivoire.',
        verbose_name='Description hero'
    )

    # ── Stats hero ────────────────────────────────────────────────────────────
    stat1_value = models.CharField(max_length=20, default='360°',    verbose_name='Stat 1 — valeur')
    stat1_label = models.CharField(max_length=60, default='Écosystème intégré', verbose_name='Stat 1 — libellé')
    stat2_value = models.CharField(max_length=20, default='24/7',    verbose_name='Stat 2 — valeur')
    stat2_label = models.CharField(max_length=60, default='Disponibilité',      verbose_name='Stat 2 — libellé')
    stat3_value = models.CharField(max_length=20, default='98%',     verbose_name='Stat 3 — valeur')
    stat3_label = models.CharField(max_length=60, default='Satisfaction',       verbose_name='Stat 3 — libellé')

    # ── Services ──────────────────────────────────────────────────────────────
    service1_title = models.CharField(max_length=80,  default='Téléconsultation',   verbose_name='Service 1 — titre')
    service1_desc  = models.TextField(default='Consultation à distance dans un environnement moderne, clair et rassurant pour le patient.', verbose_name='Service 1 — description')
    service2_title = models.CharField(max_length=80,  default='Visite à domicile',  verbose_name='Service 2 — titre')
    service2_desc  = models.TextField(default='Parcours de soins coordonné pour rapprocher les services médicaux du patient.', verbose_name='Service 2 — description')
    service3_title = models.CharField(max_length=80,  default='Suivi chronique',    verbose_name='Service 3 — titre')
    service3_desc  = models.TextField(default='Suivi intelligent des constantes, traitements et rendez-vous dans un même espace.', verbose_name='Service 3 — description')
    service4_title = models.CharField(max_length=80,  default='Dossier médical',    verbose_name='Service 4 — titre')
    service4_desc  = models.TextField(default='Ordonnances, historique et données patient regroupés dans une interface soignée.', verbose_name='Service 4 — description')

    # ── Chiffres clés ─────────────────────────────────────────────────────────
    kpi1_value = models.CharField(max_length=20, default='1 200+',   verbose_name='KPI 1 — valeur')
    kpi1_label = models.CharField(max_length=80, default='Patients suivis',        verbose_name='KPI 1 — libellé')
    kpi2_value = models.CharField(max_length=20, default='48',       verbose_name='KPI 2 — valeur')
    kpi2_label = models.CharField(max_length=80, default='Médecins partenaires',   verbose_name='KPI 2 — libellé')
    kpi3_value = models.CharField(max_length=20, default='5 400+',   verbose_name='KPI 3 — valeur')
    kpi3_label = models.CharField(max_length=80, default='Consultations réalisées',verbose_name='KPI 3 — libellé')
    kpi4_value = models.CharField(max_length=20, default='< 30 min', verbose_name='KPI 4 — valeur')
    kpi4_label = models.CharField(max_length=80, default='Temps moyen de réponse', verbose_name='KPI 4 — libellé')

    # ── Actualités ────────────────────────────────────────────────────────────
    news1_date  = models.CharField(max_length=40, default='15 Avril 2026',   verbose_name='Actu 1 — date')
    news1_title = models.CharField(max_length=200, default='Comitas e-Health renforce son expérience digitale', verbose_name='Actu 1 — titre')
    news1_text  = models.TextField(default='Une direction artistique plus forte pour mieux traduire la valeur et la confiance.', verbose_name='Actu 1 — texte')
    news2_date  = models.CharField(max_length=40, default='03 Avril 2026',   verbose_name='Actu 2 — date')
    news2_title = models.CharField(max_length=200, default='Extension des services médicaux dans de nouvelles zones', verbose_name='Actu 2 — titre')
    news3_date  = models.CharField(max_length=40, default='20 Mars 2026',    verbose_name='Actu 3 — date')
    news3_title = models.CharField(max_length=200, default='De nouveaux professionnels rejoignent l\'écosystème Comitas', verbose_name='Actu 3 — titre')

    # ── Contact & footer ──────────────────────────────────────────────────────
    contact_email   = models.EmailField(default='contact@comitas.ci',  verbose_name='Email de contact')
    contact_phone   = models.CharField(max_length=30, default='+225 00 00 00 00 00', verbose_name='Téléphone')
    contact_address = models.CharField(max_length=100, default='Abidjan, Côte d\'Ivoire', verbose_name='Adresse')
    footer_text     = models.TextField(
        default='Une plateforme de télémédecine pensée pour offrir une expérience plus élégante, '
                'rassurante et cohérente avec les ambitions de la marque Comitas.',
        verbose_name='Texte footer'
    )

    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='vitrine_updates',
        verbose_name='Modifié par',
    )

    class Meta:
        verbose_name = 'Configuration vitrine'
        verbose_name_plural = 'Configuration vitrine'

    def __str__(self):
        return 'Configuration de la page vitrine'

    @classmethod
    def get_config(cls):
        """Retourne l'instance unique, la crée si elle n'existe pas."""
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def save(self, *args, **kwargs):
        self.pk = 1  # Toujours l'instance unique
        super().save(*args, **kwargs)




class VitrineProduct(models.Model):
    """Produit affiché sur la page vitrine."""

    BADGE_CHOICES = [
        ('badge-blue',   'Bleu'),
        ('badge-green',  'Vert'),
        ('badge-red',    'Rouge'),
        ('badge-amber',  'Ambre'),
        ('badge-purple', 'Violet'),
        ('badge-grey',   'Gris'),
    ]

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name        = models.CharField(max_length=120, verbose_name='Nom du produit')
    description = models.TextField(verbose_name='Description')
    badge_label = models.CharField(max_length=60, blank=True, verbose_name='Label badge')
    badge_style = models.CharField(max_length=20, choices=BADGE_CHOICES,
                                   default='badge-blue', verbose_name='Couleur badge')
    price_label = models.CharField(max_length=60, default='Sur devis',
                                   verbose_name='Prix affiché')
    image       = models.ImageField(
        upload_to='vitrine/products/',
        null=True, blank=True,
        verbose_name='Image du produit',
        help_text='Recommandé : 400×300px, format JPG ou PNG'
    )
    order       = models.PositiveIntegerField(default=0, verbose_name='Ordre d\'affichage')
    is_active   = models.BooleanField(default=True, verbose_name='Affiché sur la vitrine')
    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Produit vitrine'
        verbose_name_plural = 'Produits vitrine'
        ordering = ['order', 'created_at']

    def __str__(self):
        return self.name



class VitrineNews(models.Model):
    """Actualité affichée sur la page vitrine."""

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    date_label  = models.CharField(max_length=60, verbose_name='Date affichée',
                                   help_text='Ex: 15 Avril 2026')
    title       = models.CharField(max_length=200, verbose_name='Titre')
    text        = models.TextField(blank=True, verbose_name='Texte',
                                   help_text='Affiché uniquement sur l\'article à la une')
    is_featured = models.BooleanField(default=False, verbose_name='Article à la une',
                                      help_text='Un seul article peut être à la une')
    image       = models.ImageField(
        upload_to='vitrine/news/',
        null=True, blank=True,
        verbose_name='Image de l\'actualité',
        help_text='Recommandé : 800×400px, format JPG ou PNG'
    )
    is_active   = models.BooleanField(default=True, verbose_name='Affiché sur la vitrine')
    order       = models.PositiveIntegerField(default=0, verbose_name='Ordre d\'affichage')
    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Actualité vitrine'
        verbose_name_plural = 'Actualités vitrine'
        ordering = ['order', '-created_at']

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        # Un seul article à la une à la fois
        if self.is_featured:
            VitrineNews.objects.exclude(pk=self.pk).update(is_featured=False)
        super().save(*args, **kwargs)

