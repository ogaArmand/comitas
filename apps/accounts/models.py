from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.db import models
from phonenumber_field.modelfields import PhoneNumberField
import uuid


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError("L'email est obligatoire")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault('is_staff', True)
        extra.setdefault('is_superuser', True)
        extra.setdefault('role', User.ADMIN)
        return self.create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    ADMIN      = 'admin'
    DOCTOR     = 'doctor'
    AGENT      = 'agent'
    PATIENT    = 'patient'
    SECRETARY  = 'secretary'
    ACCOUNTANT = 'accountant'   # ← NOUVEAU
    HR         = 'hr'           # ← NOUVEAU

    ROLE_CHOICES = [
        (ADMIN,      'Administrateur'),
        (DOCTOR,     'Médecin'),
        (AGENT,      'Agent terrain'),
        (PATIENT,    'Patient'),
        (SECRETARY,  'Secrétaire'),
        (ACCOUNTANT, 'Comptable'),   # ← NOUVEAU
        (HR,         'RH'),          # ← NOUVEAU
    ]

    id         = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email      = models.EmailField(unique=True)
    first_name = models.CharField(max_length=100)
    last_name  = models.CharField(max_length=100)
    phone      = PhoneNumberField(blank=True)
    role       = models.CharField(max_length=20, choices=ROLE_CHOICES, default=PATIENT)
    avatar     = models.ImageField(upload_to='avatars/', blank=True, null=True)
    is_active  = models.BooleanField(default=True)
    is_staff   = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD  = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    class Meta:
        verbose_name = 'Utilisateur'
        verbose_name_plural = 'Utilisateurs'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.role})"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    @property
    def is_doctor(self):
        return self.role == self.DOCTOR

    @property
    def is_patient(self):
        return self.role == self.PATIENT
