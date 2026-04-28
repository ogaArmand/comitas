from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from apps.hr.models import HRDocument
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated

from apps.patients.models import Patient
from apps.appointments.models import Appointment
from apps.consultations.models import Consultation, VitalSigns
from apps.prescriptions.models import Prescription
from apps.invoices.models import Invoice
from apps.accounts.models import User
from .serializers import (
    UserSerializer, RegisterSerializer,
    PatientListSerializer, PatientDetailSerializer,
    AppointmentSerializer, ConsultationSerializer,
    VitalSignsSerializer, PrescriptionSerializer, InvoiceSerializer,
)


# ── Helper : rôle de l'utilisateur ───────────────────────────────────────────
def _role(user):
    return getattr(user, 'role', '')

def _is_admin(user):
    return user.is_staff or _role(user) == 'admin'

def _is_doctor(user):
    return _role(user) == 'doctor'

def _is_secretary(user):
    return _role(user) == 'secretary'

def _is_manager(user):
    return _role(user) in ('admin', 'secretary')

def _is_patient(user):
    return hasattr(user, 'patient_profile')

def _is_agent(user):
    return hasattr(user, 'agent_profile')


# ── Accounts ──────────────────────────────────────────────────────────────────
class UserViewSet(viewsets.ModelViewSet):
    queryset         = User.objects.all()
    serializer_class = UserSerializer
    filter_backends  = [SearchFilter]
    search_fields    = ['email', 'first_name', 'last_name']

    @action(detail=False, methods=['get', 'patch'])
    def me(self, request):
        if request.method == 'GET':
            return Response(UserSerializer(request.user).data)
        serializer = UserSerializer(
            request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @action(detail=False, methods=['post'],
            permission_classes=[permissions.AllowAny])
    def register(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        if user.role == 'patient':
            from datetime import date
            Patient.objects.get_or_create(
                user=user,
                defaults={
                    'first_name':    user.first_name,
                    'last_name':     user.last_name,
                    'phone':         str(user.phone) if user.phone else '',
                    'email':         user.email,
                    'date_of_birth': date(1990, 1, 1),
                    'gender':        'M',
                    'created_by':    user,
                }
            )
        return Response(
            UserSerializer(user).data, status=status.HTTP_201_CREATED)


# ── Patients ──────────────────────────────────────────────────────────────────
class PatientViewSet(viewsets.ModelViewSet):
    filter_backends  = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['gender', 'commune', 'is_active']
    search_fields    = ['first_name', 'last_name', 'reference', 'phone']
    ordering_fields  = ['created_at', 'last_name']

    def get_queryset(self):
        user = self.request.user
        qs   = Patient.objects.all()

        if _is_patient(user):
            # Le patient ne voit que son propre profil
            return qs.filter(user=user)

        if _is_doctor(user):
            # Le médecin voit seulement ses patients
            # (patients qui ont eu une consultation avec lui)
            patient_ids = Consultation.objects.filter(
                doctor=user).values_list('patient_id', flat=True).distinct()
            return qs.filter(pk__in=patient_ids)

        if _is_agent(user):
            # L'agent voit les patients de ses missions
            patient_ids = Appointment.objects.filter(
                agent=user.agent_profile,
                patient__isnull=False
            ).values_list('patient_id', flat=True).distinct()
            return qs.filter(pk__in=patient_ids)

        # Admin, secrétaire, gérant → tout voir
        return qs

    def get_serializer_class(self):
        if self.action == 'list':
            return PatientListSerializer
        return PatientDetailSerializer

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def create(self, request, *args, **kwargs):
        # Seul admin/secrétaire peut créer manuellement un patient
        if _is_patient(request.user) or _is_agent(request.user):
            return Response(
                {'detail': 'Action non autorisée.'},
                status=status.HTTP_403_FORBIDDEN)
        return super().create(request, *args, **kwargs)

    @action(detail=True, methods=['get'])
    def consultations(self, request, pk=None):
        patient = self.get_object()
        qs = patient.consultations.select_related(
            'doctor', 'vital_signs').order_by('-consulted_at')
        return Response(ConsultationSerializer(qs, many=True).data)

    @action(detail=True, methods=['get'])
    def invoices(self, request, pk=None):
        patient = self.get_object()
        qs = patient.invoices.order_by('-created_at')
        return Response(InvoiceSerializer(qs, many=True).data)


# ── Rendez-vous ───────────────────────────────────────────────────────────────
class AppointmentViewSet(viewsets.ModelViewSet):
    serializer_class = AppointmentSerializer
    filter_backends  = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['status', 'appt_type', 'doctor_type', 'at_center', 'doctor']
    search_fields    = ['patient__first_name', 'patient__last_name']
    ordering_fields  = ['scheduled_at', 'created_at']

    def get_queryset(self):
        user = self.request.user
        qs   = Appointment.objects.select_related(
            'patient', 'doctor', 'doctor_profile',
            'specialty', 'agent', 'created_by'
        ).all()

        if _is_patient(user):
            # Patient → ses propres RDV
            return qs.filter(patient=user.patient_profile) | \
                   qs.filter(created_by=user, patient__isnull=True)

        if _is_agent(user):
            # Agent → ses missions assignées
            return qs.filter(agent=user.agent_profile)

        if _is_doctor(user):
            # Médecin → RDV qui lui sont attribués
            return qs.filter(doctor=user)

        # Admin, secrétaire, gérant → tout
        return qs

    def create(self, request, *args, **kwargs):
        # Seuls patients et admin/secrétaire peuvent créer des RDV
        user = request.user
        if _is_agent(user) or _is_doctor(user):
            return Response(
                {'detail': 'Action non autorisée.'},
                status=status.HTTP_403_FORBIDDEN)

        data = request.data.copy()
        specialty_id = data.pop('specialty_id', None)
        if specialty_id and specialty_id not in (None, 'null', 'None'):
            data['specialty'] = specialty_id

        for key in list(data.keys()):
            if data[key] is None or data[key] == 'null':
                data.pop(key)

        serializer = self.get_serializer(data=data)
        if not serializer.is_valid():
            import logging
            logging.getLogger(__name__).error(
                f"Appointment errors: {serializer.errors}")
            return Response(
                serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        self.perform_create(serializer)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def perform_create(self, serializer):
        serializer.save(status='pending', created_by=self.request.user)

    # ── Actions spécifiques ───────────────────────────────────────────────────

    @action(detail=False, methods=['get'])
    def my_missions(self, request):
        """Missions de l'agent connecté."""
        import logging
        logging.getLogger(__name__).error(
            f"USER={request.user.email} "
            f"ROLE={request.user.role} "
            f"HAS_AGENT_PROFILE={hasattr(request.user, 'agent_profile')}"
        )
        if not _is_agent(request.user):
            return Response(
                {'detail': 'Accès réservé aux agents terrain.'},
                status=status.HTTP_403_FORBIDDEN)
        qs = Appointment.objects.filter(
            agent=request.user.agent_profile
        ).select_related(
            'patient', 'doctor', 'doctor_profile', 'specialty', 'created_by'
        ).order_by('-scheduled_at')
        return Response(AppointmentSerializer(qs, many=True).data)

    @action(detail=True, methods=['patch'])
    def confirm(self, request, pk=None):
        """Confirmer un RDV — admin/secrétaire seulement."""
        if not (_is_admin(request.user) or _is_secretary(request.user)):
            return Response(
                {'detail': 'Action réservée à l\'administration.'},
                status=status.HTTP_403_FORBIDDEN)

        from datetime import date
        from django.utils import timezone

        appt = self.get_object()

        # Créer le patient si pas encore existant
        if appt.patient is None and appt.created_by:
            user = appt.created_by
            patient, _ = Patient.objects.get_or_create(
                user=user,
                defaults={
                    'first_name':    user.first_name,
                    'last_name':     user.last_name,
                    'phone':         str(user.phone) if user.phone else '',
                    'email':         user.email,
                    'date_of_birth': date(1990, 1, 1),
                    'gender':        'M',
                    'created_by':    request.user,
                }
            )
            appt.patient = patient

        appt.status      = Appointment.CONFIRMED
        appt.assigned_by = request.user
        appt.assigned_at = timezone.now()
        appt.save()
        return Response(AppointmentSerializer(appt).data)

    @action(detail=True, methods=['patch'])
    def cancel(self, request, pk=None):
        """Annuler un RDV."""
        appt = self.get_object()
        # Patient peut annuler son propre RDV, admin/secrétaire peut tout annuler
        user = request.user
        if _is_agent(user) or _is_doctor(user):
            return Response(
                {'detail': 'Action non autorisée.'},
                status=status.HTTP_403_FORBIDDEN)
        appt.status = Appointment.CANCELLED
        appt.save()
        return Response(AppointmentSerializer(appt).data)


# ── Consultations ─────────────────────────────────────────────────────────────
class ConsultationViewSet(viewsets.ModelViewSet):
    serializer_class = ConsultationSerializer
    filter_backends  = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['patient', 'doctor']
    ordering_fields  = ['consulted_at']

    def get_queryset(self):
        user = self.request.user
        qs   = Consultation.objects.select_related(
            'patient', 'doctor', 'vital_signs').all()

        if _is_patient(user):
            return qs.filter(patient=user.patient_profile)

        if _is_doctor(user):
            # Médecin → seulement ses consultations
            return qs.filter(doctor=user)

        if _is_agent(user):
            # Agent → pas accès aux consultations
            return qs.none()

        # Admin, secrétaire → tout (lecture)
        return qs

    def create(self, request, *args, **kwargs):
        """
        Hiérarchie : une consultation nécessite un RDV confirmé.
        Seul le médecin (ou admin) peut créer une consultation.
        """
        user = request.user

        if _is_patient(user) or _is_agent(user) or _is_secretary(user):
            return Response(
                {'detail': 'Seul un médecin peut créer une consultation.'},
                status=status.HTTP_403_FORBIDDEN)

        # Vérifier qu'il existe un RDV confirmé pour ce patient
        patient_id = request.data.get('patient')
        if patient_id:
            has_confirmed_appt = Appointment.objects.filter(
                patient_id=patient_id,
                status=Appointment.CONFIRMED,
            ).exists()
            if not has_confirmed_appt:
                return Response(
                    {'detail': 'Aucun rendez-vous confirmé pour ce patient. '
                               'Une consultation nécessite un RDV confirmé.'},
                    status=status.HTTP_400_BAD_REQUEST)

        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(doctor=self.request.user)

    def update(self, request, *args, **kwargs):
        """Seul le médecin auteur peut modifier sa consultation."""
        consultation = self.get_object()
        if _is_doctor(request.user) and consultation.doctor != request.user:
            return Response(
                {'detail': 'Vous ne pouvez modifier que vos propres consultations.'},
                status=status.HTTP_403_FORBIDDEN)
        return super().update(request, *args, **kwargs)


# ── Prescriptions / Ordonnances ───────────────────────────────────────────────
class PrescriptionViewSet(viewsets.ModelViewSet):
    serializer_class = PrescriptionSerializer

    def get_queryset(self):
        user = self.request.user
        qs   = Prescription.objects.prefetch_related('items').select_related(
            'consultation', 'doctor').all()

        if _is_patient(user):
            return qs.filter(consultation__patient=user.patient_profile)

        if _is_doctor(user):
            # Médecin → seulement ses ordonnances
            return qs.filter(doctor=user)

        if _is_agent(user):
            return qs.none()

        if _is_secretary(user):
            # Secrétaire → lecture seule (pas de création)
            return qs

        return qs

    def create(self, request, *args, **kwargs):
        """
        Hiérarchie : une ordonnance nécessite une consultation existante.
        Seul le médecin peut créer une ordonnance.
        """
        user = request.user

        if not _is_doctor(user) and not _is_admin(user):
            return Response(
                {'detail': 'Seul un médecin peut émettre une ordonnance.'},
                status=status.HTTP_403_FORBIDDEN)

        consultation_id = request.data.get('consultation')
        if not consultation_id:
            return Response(
                {'detail': 'Une ordonnance doit être liée à une consultation.'},
                status=status.HTTP_400_BAD_REQUEST)

        # Vérifier que la consultation existe
        try:
            consultation = Consultation.objects.get(pk=consultation_id)
        except Consultation.DoesNotExist:
            return Response(
                {'detail': 'Consultation introuvable.'},
                status=status.HTTP_404_NOT_FOUND)

        # Vérifier que cette consultation n'a pas déjà une ordonnance
        if hasattr(consultation, 'prescription'):
            return Response(
                {'detail': 'Cette consultation a déjà une ordonnance.'},
                status=status.HTTP_400_BAD_REQUEST)

        # Médecin ne peut créer que pour ses propres consultations
        if _is_doctor(user) and consultation.doctor != user:
            return Response(
                {'detail': 'Vous ne pouvez créer une ordonnance que pour '
                           'vos propres consultations.'},
                status=status.HTTP_403_FORBIDDEN)

        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(doctor=self.request.user)

    def destroy(self, request, *args, **kwargs):
        """Seul le médecin auteur ou admin peut supprimer."""
        prescription = self.get_object()
        if _is_doctor(request.user) and prescription.doctor != request.user:
            return Response(
                {'detail': 'Action non autorisée.'},
                status=status.HTTP_403_FORBIDDEN)
        if _is_secretary(request.user):
            return Response(
                {'detail': 'Action non autorisée.'},
                status=status.HTTP_403_FORBIDDEN)
        return super().destroy(request, *args, **kwargs)


# ── Factures ──────────────────────────────────────────────────────────────────
class InvoiceViewSet(viewsets.ModelViewSet):
    serializer_class = InvoiceSerializer
    filter_backends  = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['status', 'payment_method', 'patient']

    def get_queryset(self):
        user = self.request.user
        qs   = Invoice.objects.prefetch_related('items').select_related(
            'patient').all()

        if _is_patient(user):
            return qs.filter(patient=user.patient_profile)

        if _is_doctor(user):
            # Médecin → pas accès aux factures
            return qs.none()

        if _is_agent(user):
            return qs.none()

        # Admin, secrétaire, gérant → tout
        return qs

    def create(self, request, *args, **kwargs):
        """Seuls admin et secrétaire peuvent créer des factures."""
        if _is_doctor(request.user) or _is_agent(request.user) or \
                _is_patient(request.user):
            return Response(
                {'detail': 'Action non autorisée.'},
                status=status.HTTP_403_FORBIDDEN)
        return super().create(request, *args, **kwargs)

    @action(detail=True, methods=['post'], url_path='pay')
    def pay(self, request, pk=None):
      
        invoice = self.get_object()

        # Le patient ne peut payer que sa propre facture
        if _is_patient(request.user):
            if not invoice.patient == request.user.patient_profile:
                return Response(
                    {'detail': 'Accès refusé.'},
                    status=status.HTTP_403_FORBIDDEN)

        if invoice.status == Invoice.PAID:
            return Response({'detail': 'Facture déjà payée.'}, status=400)

        from django.utils import timezone
        invoice.status         = Invoice.PAID
        invoice.payment_method = request.data.get('payment_method', Invoice.MOBILE_MONEY)
        invoice.paid_at        = timezone.now()
        invoice.save()

        # ── Comptabilisation automatique ──────────────────────────────────
        accounting_warning = None
        try:
            from apps.accounting.invoice_accounting_service import generate_invoice_accounting_entry
            e1, e2 = generate_invoice_accounting_entry(invoice, user=request.user)
            accounting_info = {
                'entry_vente':       e1.entry_number,
                'entry_encaissement': e2.entry_number,
                'status':            'posted',
            }
        except Exception as acc_error:
            accounting_info = {
                'status':  'failed',
                'message': str(acc_error),
            }
            accounting_warning = str(acc_error)

        # ── Notification ──────────────────────────────────────────────────
        try:
            from apps.notifications.firebase import notify_invoice_paid
            notify_invoice_paid(invoice)
        except Exception:
            pass

        data = InvoiceSerializer(invoice).data
        data['accounting'] = accounting_info
        if accounting_warning:
            data['accounting_warning'] = accounting_warning

        return Response(data)





class MyHRDocumentsAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        '''Liste les documents de l'employé connecté'''
        docs = HRDocument.objects.filter(employee=request.user)
        data = [{
            'id':         str(d.id),
            'reference':  d.reference,
            'doc_type':   d.doc_type,
            'doc_label':  d.get_doc_type_display(),
            'doc_icon':   d.doc_type_icon,
            'status':     d.status,
            'status_label': d.get_status_display(),
            'status_color': d.status_color,
            'reason':     d.reason,
            'created_at': d.created_at.isoformat(),
            'is_available': d.is_available,
            'pdf_url':    request.build_absolute_uri(d.pdf_file.url) if d.is_available else None,
        } for d in docs]
        return Response(data)

    def post(self, request):
        '''Créer une demande de document'''
        doc_type = request.data.get('doc_type')
        if doc_type not in dict(HRDocument.DOC_TYPE_CHOICES):
            return Response({'error': 'Type invalide'}, status=status.HTTP_400_BAD_REQUEST)

        doc = HRDocument(
            employee = request.user,
            doc_type = doc_type,
            reason   = request.data.get('reason', ''),
        )
        if doc_type == HRDocument.ABSENCE_AUTH:
            doc.absence_start  = request.data.get('absence_start')
            doc.absence_end    = request.data.get('absence_end')
            doc.absence_reason = request.data.get('absence_reason', '')

        doc.save()
        return Response({
            'id':        str(doc.id),
            'reference': doc.reference,
            'status':    doc.status,
            'message':   f'Demande {doc.reference} soumise avec succès.',
        }, status=status.HTTP_201_CREATED)