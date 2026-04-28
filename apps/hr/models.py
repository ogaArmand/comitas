# apps/hr/models.py
from django.db import models
from django.conf import settings
import uuid


class StaffProfile(models.Model):
    """Profil RH complet d'un employé (admin, secrétaire, agent, médecin)"""
    CDI        = 'cdi'
    CDD        = 'cdd'
    FREELANCE  = 'freelance'
    INTERN     = 'intern'
    CONTRACT_CHOICES = [
        (CDI,       'CDI'),
        (CDD,       'CDD'),
        (FREELANCE, 'Freelance / Honoraires'),
        (INTERN,    'Stagiaire'),
    ]

    ACTIVE     = 'active'
    INACTIVE   = 'inactive'
    SUSPENDED  = 'suspended'
    STATUS_CHOICES = [
        (ACTIVE,    'Actif'),
        (INACTIVE,  'Inactif'),
        (SUSPENDED, 'Suspendu'),
    ]

    id              = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user            = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='staff_profile'
    )
    employee_id     = models.CharField(max_length=20, unique=True, blank=True,
                                       help_text='Matricule employé')
    job_title       = models.CharField(max_length=100, blank=True)
    department      = models.CharField(max_length=100, blank=True)
    contract_type   = models.CharField(max_length=20, choices=CONTRACT_CHOICES, default=CDI)
    status          = models.CharField(max_length=20, choices=STATUS_CHOICES, default=ACTIVE)
    hire_date       = models.DateField(null=True, blank=True)
    end_date        = models.DateField(null=True, blank=True,
                                       help_text='Date de fin (CDD, fin de contrat)')
    base_salary     = models.DecimalField(max_digits=12, decimal_places=2, default=0,
                                          help_text='Salaire de base mensuel en FCFA')
    phone_pro       = models.CharField(max_length=20, blank=True,
                                       help_text='Téléphone professionnel')
    address         = models.TextField(blank=True)
    emergency_contact_name  = models.CharField(max_length=100, blank=True)
    emergency_contact_phone = models.CharField(max_length=20, blank=True)
    national_id     = models.CharField(max_length=50, blank=True,
                                       help_text='Numéro CNI / Passeport')
    cnps_number     = models.CharField(max_length=50, blank=True,
                                       help_text='Numéro CNPS')
    bank_name       = models.CharField(max_length=100, blank=True)
    bank_account    = models.CharField(max_length=50, blank=True,
                                       help_text='RIB / IBAN')
    notes           = models.TextField(blank=True)
    created_at      = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Profil RH'
        verbose_name_plural = 'Profils RH'
        ordering = ['user__last_name', 'user__first_name']

    def __str__(self):
        return f"{self.user.full_name} – {self.job_title}"

    def save(self, *args, **kwargs):
        if not self.employee_id:
            count = StaffProfile.objects.count() + 1
            self.employee_id = f"EMP-{count:04d}"
        super().save(*args, **kwargs)

    @property
    def full_name(self):
        return self.user.full_name

    @property
    def is_active(self):
        return self.status == self.ACTIVE

    @property
    def seniority_years(self):
        if not self.hire_date:
            return 0
        from datetime import date
        delta = date.today() - self.hire_date
        return delta.days // 365


class LeaveRequest(models.Model):
    """Demande de congé"""
    ANNUAL    = 'annual'
    SICK      = 'sick'
    MATERNITY = 'maternity'
    PATERNITY = 'paternity'
    UNPAID    = 'unpaid'
    OTHER     = 'other'
    LEAVE_TYPE_CHOICES = [
        (ANNUAL,    'Congé annuel'),
        (SICK,      'Arrêt maladie'),
        (MATERNITY, 'Congé maternité'),
        (PATERNITY, 'Congé paternité'),
        (UNPAID,    'Congé sans solde'),
        (OTHER,     'Autre'),
    ]

    PENDING  = 'pending'
    APPROVED = 'approved'
    REJECTED = 'rejected'
    STATUS_CHOICES = [
        (PENDING,  'En attente'),
        (APPROVED, 'Approuvé'),
        (REJECTED, 'Refusé'),
    ]

    id           = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee     = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='leave_requests'
    )
    leave_type   = models.CharField(max_length=20, choices=LEAVE_TYPE_CHOICES, default=ANNUAL)
    start_date   = models.DateField()
    end_date     = models.DateField()
    reason       = models.TextField(blank=True)
    status       = models.CharField(max_length=20, choices=STATUS_CHOICES, default=PENDING)
    reviewed_by  = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='leaves_reviewed'
    )
    reviewed_at  = models.DateTimeField(null=True, blank=True)
    review_note  = models.TextField(blank=True)
    created_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Demande de congé'
        verbose_name_plural = 'Demandes de congés'
        ordering = ['-created_at']

    def __str__(self):
        return f"Congé {self.employee.full_name} – {self.start_date} au {self.end_date}"

    @property
    def duration_days(self):
        return (self.end_date - self.start_date).days + 1






# ══════════════════════════════════════════════════════════════════════════════
# DOCUMENTS RH
# ══════════════════════════════════════════════════════════════════════════════
class HRDocument(models.Model):

    # ── Types ─────────────────────────────────────────────────────────────────
    WORK_CERTIFICATE    = 'work_certificate'
    FIRST_SERVICE_CERT  = 'first_service_cert'
    ABSENCE_AUTH        = 'absence_auth'
    WORK_CONTRACT       = 'work_contract'

    DOC_TYPE_CHOICES = [
        (WORK_CERTIFICATE,   'Attestation de travail'),
        (FIRST_SERVICE_CERT, 'Certificat de première prise de service'),
        (ABSENCE_AUTH,       'Autorisation d\'absence'),
        (WORK_CONTRACT,      'Contrat de travail'),
    ]

    # ── Statuts workflow ──────────────────────────────────────────────────────
    PENDING      = 'pending'
    APPROVED     = 'approved'
    REJECTED     = 'rejected'
    GENERATED    = 'generated'
    PENDING_SIGN = 'pending_sign'   # ← NOUVEAU
    SIGNED       = 'signed'         # ← NOUVEAU

    STATUS_CHOICES = [
        (PENDING,      'En attente'),
        (APPROVED,     'Approuvée'),
        (REJECTED,     'Refusée'),
        (GENERATED,    'PDF généré'),
        (PENDING_SIGN, 'En attente signature DG'),   # ← NOUVEAU
        (SIGNED,       'Signé — disponible'),         # ← NOUVEAU
    ]

    id        = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference = models.CharField(max_length=30, unique=True, editable=False)

    employee  = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='hr_documents'
    )

    doc_type  = models.CharField(max_length=30, choices=DOC_TYPE_CHOICES)
    status    = models.CharField(max_length=20, choices=STATUS_CHOICES, default=PENDING)
    reason    = models.TextField(blank=True)

    # Champs spécifiques : Autorisation d'absence
    absence_start  = models.DateField(null=True, blank=True)
    absence_end    = models.DateField(null=True, blank=True)
    absence_reason = models.TextField(blank=True)

    # Champs spécifiques : Contrat de travail
    contract_type   = models.CharField(max_length=20, blank=True)
    contract_start  = models.DateField(null=True, blank=True)
    contract_end    = models.DateField(null=True, blank=True)
    contract_salary = models.DecimalField(max_digits=12, decimal_places=2,
                                          null=True, blank=True)

    # Traitement admin/RH
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='hr_docs_reviewed'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField(blank=True)

    # PDF généré
    pdf_file     = models.FileField(upload_to='hr_documents/', null=True, blank=True)
    generated_at = models.DateTimeField(null=True, blank=True)

    # ── NOUVEAUX CHAMPS : document signé ──────────────────────────────────────
    signed_file = models.FileField(
        upload_to='hr_documents/signed/',
        null=True, blank=True,
        verbose_name='Document signé scanné',
        help_text='Scan PDF du document signé par le Directeur Général',
    )
    signed_at = models.DateTimeField(null=True, blank=True)
    signed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='hr_documents_signed',
        verbose_name='Signé (joint) par',
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Document RH'
        verbose_name_plural = 'Documents RH'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.reference} – {self.get_doc_type_display()} – {self.employee.full_name}"

    def save(self, *args, **kwargs):
        if not self.reference:
            from datetime import date
            count = HRDocument.objects.count() + 1
            prefix = {
                self.WORK_CERTIFICATE:   'ATT',
                self.FIRST_SERVICE_CERT: 'CPS',
                self.ABSENCE_AUTH:       'ABS',
                self.WORK_CONTRACT:      'CTR',
            }.get(self.doc_type, 'DOC')
            self.reference = f"{prefix}-{date.today().year}-{count:04d}"
        super().save(*args, **kwargs)

    @property
    def is_available(self):
        # Téléchargeable par l'employé seulement quand signé
        return self.status == self.SIGNED and bool(self.signed_file)

    @property
    def absence_duration(self):
        if self.absence_start and self.absence_end:
            return (self.absence_end - self.absence_start).days + 1
        return None

    @property
    def doc_type_icon(self):
        return {
            self.WORK_CERTIFICATE:   '📄',
            self.FIRST_SERVICE_CERT: '🎓',
            self.ABSENCE_AUTH:       '📅',
            self.WORK_CONTRACT:      '📝',
        }.get(self.doc_type, '📄')

    @property
    def status_color(self):
        return {
            self.PENDING:      'amber',
            self.APPROVED:     'blue',
            self.REJECTED:     'red',
            self.GENERATED:    'amber',
            self.PENDING_SIGN: 'purple',
            self.SIGNED:       'green',
        }.get(self.status, 'grey')