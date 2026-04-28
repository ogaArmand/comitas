from django.views.generic import TemplateView, ListView, DetailView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth import authenticate, login, logout
from django.shortcuts import redirect, render, get_object_or_404
from django.views import View
from django.utils import timezone
from django.db.models import Count, Sum, Q
from django.http import HttpResponseForbidden
from django.contrib import messages
from apps.patients.models import Patient
from apps.appointments.models import Appointment
from apps.consultations.models import Consultation
from apps.invoices.models import Invoice
from apps.prescriptions.models import Prescription
from django.core.exceptions import ValidationError
from django.views.generic import ListView, DetailView, View, CreateView
from django.contrib.auth.mixins import LoginRequiredMixin
from datetime import date, timedelta
import calendar

from apps.accounting.models import Expense, ExpenseCategory, SalaryPayment
from apps.hr.models import StaffProfile, LeaveRequest ,HRDocument
from apps.invoices.models import Invoice
from apps.accounts.models import User

from apps.accounting.models import PayrollRunEmployee, PayrollProfile
from apps.accounting.forms import PayrollRunEmployeeSelectionFormSet
from apps.accounting.payroll_services import generate_selected_payroll_run_payslips
from django.contrib.auth.decorators import login_required
from django.views import View
from django.http import HttpResponse, FileResponse
from django.utils import timezone
from django.template.loader import render_to_string
from django.conf import settings
import os, io

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.views import View

from apps.hr.models import StaffProfile
from apps.accounting.models import PayrollRun, PayrollRunEmployee, PayrollProfile
from apps.accounting.forms import PayrollRunEmployeeSelectionFormSet

from apps.accounting.models import (
    Expense, ExpenseCategory, SalaryPayment,
    Journal, Account, ThirdParty,
    AccountingEntry, AccountingPeriod,
)
from apps.accounting.forms import (
    AccountingEntryForm,
    AccountingEntryLineFormSet,
)
from django.urls import reverse_lazy
from django.db import transaction


from django.views.generic import ListView, TemplateView, View
from django.utils import timezone
from weasyprint import HTML


from apps.accounting.models import AccountingPeriod, FiscalYear

from apps.accounting.financial_statements import (
    build_income_statement,
    build_balance_sheet,
    build_financial_dashboard,
)
from apps.accounting.services import (
    build_balance_report,
    build_general_ledger,
    build_third_party_balance,
    build_third_party_ledger,
)

from django.http import HttpResponse

from apps.accounting.models import (
    PayrollProfile,
    PayrollComponent,
    PayrollRun,
    Payslip,
)
from apps.accounting.forms import (
    PayrollProfileForm,
    PayrollComponentForm,
    PayrollRunForm,
)
from apps.accounting.payroll_services import generate_payroll_run_payslips
from apps.accounting.payroll_accounting_service import generate_payroll_accounting_entry


# Ajouter imports
from apps.accounting.invoice_accounting_service import generate_invoice_accounting_entry
from apps.accounting.expense_accounting_service import generate_expense_accounting_entry

# Remplacer InvoiceDetailView et ExpenseDetailView
# par les versions dans all_accounting_corrections.py
# ══════════════════════════════════════════════════════════════════════════════
# ── Mixins de contrôle d'accès par rôle ──────────────────────────────────────
# ══════════════════════════════════════════════════════════════════════════════
class RoleRequiredMixin(LoginRequiredMixin):
    allowed_roles = []
    login_url     = '/login/'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        role = getattr(request.user, 'role', '')
        if self.allowed_roles and role not in self.allowed_roles:
            return render(request, 'web/errors/access_denied.html', status=403)
        return super().dispatch(request, *args, **kwargs)



class AdminSecretaryMixin(RoleRequiredMixin):
    """Création/modification patients, RDV, factures."""
    allowed_roles = ['admin', 'secretary']


class AdminOnlyMixin(RoleRequiredMixin):
    """Admin uniquement — configuration."""
    allowed_roles = ['admin']

class DoctorMixin(RoleRequiredMixin):
    """Médecin uniquement."""
    allowed_roles = ['doctor']

class DoctorOrAdminMixin(RoleRequiredMixin):
    """Médecin ou admin — créer consultations, ordonnances."""
    allowed_roles = ['doctor', 'admin']


class AllStaffMixin(RoleRequiredMixin):
    """Tout le staff (admin, doctor, secretary)."""
    allowed_roles = ['admin', 'doctor', 'secretary', 'accountant', 'hr', 'agent']

class AgentMixin(RoleRequiredMixin):
    allowed_roles = ['agent']

class AccountantMixin(RoleRequiredMixin):
    allowed_roles = ['admin', 'accountant']

class AccountingAccessMixin(RoleRequiredMixin):
    """Tout ce qui est comptabilité — admin + secrétaire + comptable."""
    allowed_roles = ['admin', 'secretary', 'accountant']

class HRMixin(RoleRequiredMixin):
    allowed_roles = ['admin', 'hr']

class HRAccessMixin(RoleRequiredMixin):
    """Module RH complet — admin + RH."""
    allowed_roles = ['admin', 'hr']

# Ajouter ce mixin après HRAccessMixin
class HRDocumentAccessMixin(RoleRequiredMixin):
    """Documents RH — admin + RH + secrétaire."""
    allowed_roles = ['admin', 'hr', 'secretary']

class SecretaryMixin(RoleRequiredMixin):
    allowed_roles = ['admin', 'secretary']

class PatientMixin(RoleRequiredMixin):
    allowed_roles = ['patient']





# apps/web/views.py

def _get_dashboard_url(user):
    """Retourne le nom d'URL du dashboard selon le rôle."""
    role = getattr(user, 'role', '')
    return {
        'admin':      'web:dashboard',
        'doctor':     'web:doctor-dashboard',
        'secretary':  'web:secretary-dashboard',
        'agent':      'web:agent-dashboard',
        'accountant': 'web:accountant-dashboard',
        'hr':         'web:hr-role-dashboard',
        'patient':    'web:patient-self-dashboard',
    }.get(role, 'web:dashboard')


def _redirect_by_role(user):
    """Retourne un redirect vers le bon dashboard."""
    return redirect(_get_dashboard_url(user))



# def _redirect_by_role(user):
#     """Redirige vers le bon dashboard selon le rôle."""
#     role = getattr(user, 'role', '')
#     return {
#         'admin':      'web:dashboard',
#         'doctor':     'web:doctor-dashboard',
#         'secretary':  'web:secretary-dashboard',
#         'agent':      'web:agent-dashboard',
#         'accountant': 'web:accountant-dashboard',
#         'hr':         'web:hr-role-dashboard',
#         'patient':    'web:patient-self-dashboard', 
#     }.get(role, 'web:dashboard')


# def _redirect_by_role(user):
#     """Redirige vers le bon dashboard selon le rôle."""
#     role = getattr(user, 'role', '')
#     url_name = {
#         'admin':      'web:dashboard',
#         'doctor':     'web:doctor-dashboard',
#         'secretary':  'web:secretary-dashboard',
#         'agent':      'web:agent-dashboard',
#         'accountant': 'web:accountant-dashboard',
#         'hr':         'web:hr-role-dashboard',
#     }.get(role, 'web:dashboard')
#     return redirect(url_name)

# ══════════════════════════════════════════════════════════════════════════════
# ── Auth ──────────────────────────────────────────════════════════════════════
# ══════════════════════════════════════════════════════════════════════════════

class LoginView(View):
    template_name = 'web/auth/login.html'
    # template_name = 'vitrine/registration/login.html'

    def get(self, request):
        if request.user.is_authenticated:
            return redirect(_redirect_by_role(request.user))
        return render(request, self.template_name)

    def post(self, request):
        action = request.POST.get('action', 'login')
        if action == 'register':
            return self._register(request)
        role = getattr(request.user, 'role', '') if request.user.is_authenticated else ''
        if role == 'agent':
            if request.user.is_authenticated:
                logout(request)
            return render(request, 'web/errors/access_denied.html', status=403)
        return self._login(request)

    def _login(self, request):
        email    = request.POST.get('email')
        password = request.POST.get('password')
        user     = authenticate(request, email=email, password=password)
        if user:
            login(request, user)
            # Redirection selon le rôle
            return _redirect_by_role(user)
        return render(request, self.template_name,
                      {'error': 'Identifiants incorrects.'})

    def _register(self, request):
        from apps.accounts.models import User
        first_name = request.POST.get('first_name', '').strip()
        last_name  = request.POST.get('last_name', '').strip()
        email      = request.POST.get('email', '').strip()
        phone      = request.POST.get('phone', '').strip()
        password   = request.POST.get('password', '')
        password2  = request.POST.get('password2', '')

        if password != password2:
            return render(request, self.template_name,
                          {'register_error': 'Les mots de passe ne correspondent pas.'})
        if len(password) < 8:
            return render(request, self.template_name,
                          {'register_error': 'Le mot de passe doit contenir au moins 8 caractères.'})
        if User.objects.filter(email=email).exists():
            return render(request, self.template_name,
                          {'register_error': 'Un compte avec cet email existe déjà.'})
        try:
            from datetime import date
            user = User.objects.create_user(
                email=email, password=password,
                first_name=first_name, last_name=last_name,
                phone=phone, role=User.PATIENT,
            )
            Patient.objects.create(
                user=user, first_name=first_name, last_name=last_name,
                phone=phone, email=email,
                date_of_birth=date(2000, 1, 1), gender='M',
            )
            login(request, user)
            return redirect('web:dashboard')
        except Exception as e:
            return render(request, self.template_name,
                          {'register_error': f'Erreur : {e}'})


def logout_view(request):
    logout(request)
    return redirect('web:login')


class HomeView(View):
    def get(self, request):
        if request.user.is_authenticated:
            return redirect(_redirect_by_role(request.user))
        return redirect('web:login')


# ══════════════════════════════════════════════════════════════════════════════
# ── Dashboard Admin / Secrétaire ─────────────════════════════════════════════
# ══════════════════════════════════════════════════════════════════════════════

class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'web/dashboard.html'
    login_url     = '/login/'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        role = getattr(request.user, 'role', '')
        if role == 'doctor':     return redirect('web:doctor-dashboard')
        if role == 'secretary':  return redirect('web:secretary-dashboard')
        if role == 'agent':      return redirect('web:agent-dashboard')
        if role == 'accountant': return redirect('web:accountant-dashboard')
        if role == 'hr':         return redirect('web:hr-role-dashboard')
        if role == 'patient':    return redirect('web:patient-self-dashboard')
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx   = super().get_context_data(**kwargs)
        today = timezone.now().date()
        user  = self.request.user
        role  = getattr(user, 'role', '')

        ctx['role']                = role
        ctx['total_patients']      = Patient.objects.filter(is_active=True).count()
        ctx['today_appointments']  = Appointment.objects.filter(
            scheduled_at__date=today).count()
        ctx['consultations_month'] = Consultation.objects.filter(
            consulted_at__year=today.year,
            consulted_at__month=today.month).count()
        ctx['urgent_pending']      = Appointment.objects.filter(
            appt_type='urgent', status='pending').count()

        # Secrétaire voit la facturation
        if role in ('admin', 'secretary'):
            ctx['revenue_month'] = Invoice.objects.filter(
                status='paid',
                created_at__year=today.year,
                created_at__month=today.month,
            ).aggregate(total=Sum('items__unit_price'))['total'] or 0
            ctx['pending_invoices'] = (
                Invoice.objects.filter(status='pending')
                .select_related('patient').order_by('-created_at')[:5]
            )

        ctx['today_appointments_list'] = (
            Appointment.objects.filter(scheduled_at__date=today)
            .select_related('patient', 'doctor').order_by('scheduled_at')[:8]
        )
        ctx['recent_patients'] = (
            Patient.objects.filter(is_active=True).order_by('-created_at')[:5]
        )
        return ctx


# ══════════════════════════════════════════════════════════════════════════════
# ── Dashboard Médecin ─────────────────────────════════════════════════════════
# ══════════════════════════════════════════════════════════════════════════════

# class DoctorDashboardView(DoctorMixin, TemplateView):
#     template_name = 'web/doctor_dashboard.html'

#     def get_context_data(self, **kwargs):
#         ctx   = super().get_context_data(**kwargs)
#         today = timezone.now().date()
#         user  = self.request.user

#         # Seulement ses RDV
#         ctx['today_appointments'] = (
#             Appointment.objects.filter(
#                 doctor=user, scheduled_at__date=today
#             ).select_related('patient').order_by('scheduled_at')
#         )
#         # Seulement ses consultations
#         ctx['recent_consultations'] = (
#             Consultation.objects.filter(doctor=user)
#             .select_related('patient', 'vital_signs')
#             .order_by('-consulted_at')[:5]
#         )
#         # Ses ordonnances récentes
#         ctx['recent_prescriptions'] = (
#             Prescription.objects.filter(doctor=user)
#             .select_related('consultation__patient')
#             .order_by('-created_at')[:5]
#         )
#         ctx['total_patients'] = (
#             Patient.objects.filter(
#                 consultations__doctor=user
#             ).distinct().count()
#         )
#         ctx['consultations_month'] = Consultation.objects.filter(
#             doctor=user,
#             consulted_at__year=today.year,
#             consulted_at__month=today.month,
#         ).count()
#         return ctx

class DoctorDashboardView(DoctorMixin, TemplateView):
    template_name = 'web/doctor_dashboard.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        today = timezone.now().date()
        user = self.request.user

        # Seulement ses RDV
        today_appointments = (
            Appointment.objects.filter(
                doctor=user,
                scheduled_at__date=today
            )
            .select_related('patient')
            .order_by('scheduled_at')
        )

        ctx['today_appointments'] = today_appointments

        # Déplacements en cours
        ctx['tracking_appointments'] = today_appointments.filter(
            status='confirmed',
            at_center=False
        )

        # Seulement ses consultations
        ctx['recent_consultations'] = (
            Consultation.objects.filter(doctor=user)
            .select_related('patient', 'vital_signs')
            .order_by('-consulted_at')[:5]
        )

        # Ses ordonnances récentes
        ctx['recent_prescriptions'] = (
            Prescription.objects.filter(doctor=user)
            .select_related('consultation__patient')
            .order_by('-created_at')[:5]
        )

        ctx['total_patients'] = (
            Patient.objects.filter(
                consultations__doctor=user
            ).distinct().count()
        )

        ctx['consultations_month'] = Consultation.objects.filter(
            doctor=user,
            consulted_at__year=today.year,
            consulted_at__month=today.month,
        ).count()

        return ctx
# ══════════════════════════════════════════════════════════════════════════════
# ── Patients ──────────────────────────════════════════════════════════════════
# ══════════════════════════════════════════════════════════════════════════════

# ══════════════════════════════════════════════════════════════════════════════
# SECRÉTAIRE
# ══════════════════════════════════════════════════════════════════════════════
class SecretaryDashboardView(SecretaryMixin, View):
    def get(self, request):
        from datetime import date
        from django.db.models import Sum, F, ExpressionWrapper, DecimalField
        from apps.invoices.models import InvoiceItem
        from apps.patients.models import Patient

        today = date.today()

        today_qs = Appointment.objects.filter(
            scheduled_at__date=today
        ).select_related('patient', 'doctor').order_by('scheduled_at')

        pending_inv = Invoice.objects.filter(
            status='pending'
        ).select_related('patient').order_by('-created_at')[:10]

        # total calculé via les items (total n'est pas un champ DB)
        pending_amount = InvoiceItem.objects.filter(
            invoice__status='pending',
        ).aggregate(
            total=Sum(
                ExpressionWrapper(
                    F('quantity') * F('unit_price'),
                    output_field=DecimalField()
                )
            )
        )['total'] or 0

        ctx = {
            'today':                   today,
            'today_appointments':      today_qs.count(),
            'pending_appointments':    today_qs.filter(status='pending').count(),
            'today_appointments_list': today_qs[:8],
            'total_patients':          Patient.objects.count(),
            'pending_invoices_count':  Invoice.objects.filter(status='pending').count(),
            'pending_invoices_amount': pending_amount,
            'pending_invoices':        pending_inv,
            'consultations_month':     Consultation.objects.filter(
                                           consulted_at__year=today.year,
                                           consulted_at__month=today.month
                                       ).count(),
            'urgent_pending':          Appointment.objects.filter(
                                           status='pending', appt_type='home'
                                       ).count(),
            'recent_patients':         Patient.objects.order_by('-created_at')[:8],
        }
        return render(request, 'web/secretary_dashboard.html', ctx)

# ══════════════════════════════════════════════════════════════════════════════
# AGENT TERRAIN
# ══════════════════════════════════════════════════════════════════════════════

class AgentDashboardView(AgentMixin, View):
    def get(self, request):
        from datetime import date

        today = date.today()
        user  = request.user

        try:
            from apps.agents.models import AgentProfile  # ← corrigé
            agent_profile = AgentProfile.objects.get(user=user)
        except Exception:
            agent_profile = None

        base_qs = Appointment.objects.filter(
            agent=agent_profile
        ).select_related('patient', 'doctor') if agent_profile else Appointment.objects.none()

        today_missions  = base_qs.filter(
            scheduled_at__date=today
        ).order_by('scheduled_at')

        recent_missions = base_qs.exclude(
            scheduled_at__date=today
        ).order_by('-scheduled_at')[:10]

        try:
            from apps.notifications.models import Alert
            active_alerts = Alert.objects.filter(
                agent=agent_profile, resolved=False
            ).order_by('-created_at')[:5]
        except Exception:
            active_alerts = []

        ctx = {
            'today':              today,
            'agent_profile':      agent_profile,
            'today_missions':     today_missions,
            'missions_today':     today_missions.count(),
            'missions_done_today': today_missions.filter(status='done').count(),
            'missions_month':     base_qs.filter(
                                      scheduled_at__year=today.year,
                                      scheduled_at__month=today.month,
                                      status='done'
                                  ).count(),
            'pending_missions':   base_qs.filter(
                                      status__in=['pending', 'confirmed']
                                  ).count(),
            'active_alerts':      active_alerts,
            'recent_missions':    recent_missions,
            'mission_today':      today_missions.filter(status='in_progress').exists(),
        }
        return render(request, 'web/agent_dashboard.html', ctx)


# ══════════════════════════════════════════════════════════════════════════════
# COMPTABLE
# ══════════════════════════════════════════════════════════════════════════════
class AccountantDashboardView(AccountantMixin, View):
    def get(self, request):
        from datetime import date
        from django.db.models import Sum, F, ExpressionWrapper, DecimalField
        from apps.accounting.models import AccountingEntry, Expense
        from apps.invoices.models import InvoiceItem

        today = date.today()

        # ── Revenus du mois ───────────────────────────────────────────────────
        # Sum des lignes (items) des factures payées ce mois
        revenue_month = InvoiceItem.objects.filter(
            invoice__status='paid',
            invoice__paid_at__year=today.year,
            invoice__paid_at__month=today.month,
        ).aggregate(
            total=Sum(
                ExpressionWrapper(
                    F('quantity') * F('unit_price'),
                    output_field=DecimalField()
                )
            )
        )['total'] or 0

        # ── Dépenses du mois ──────────────────────────────────────────────────
        expenses_month = Expense.objects.filter(
            status='paid',
            paid_at__year=today.year,
            paid_at__month=today.month,
        ).aggregate(total=Sum('amount'))['total'] or 0

        # ── Factures en attente ───────────────────────────────────────────────
        pending_inv = Invoice.objects.filter(
            status='pending'
        ).select_related('patient').order_by('-created_at')[:8]

        # Montant en attente — sum des items des factures pending
        pending_amount = InvoiceItem.objects.filter(
            invoice__status='pending',
        ).aggregate(
            total=Sum(
                ExpressionWrapper(
                    F('quantity') * F('unit_price'),
                    output_field=DecimalField()
                )
            )
        )['total'] or 0

        # ── Dépenses non comptabilisées ───────────────────────────────────────
        posted_ids = list(
            AccountingEntry.objects.filter(
                source_module='expense'
            ).values_list('source_id', flat=True)
        )
        unposted_expenses = Expense.objects.filter(
            status='paid'
        ).exclude(id__in=posted_ids).order_by('-paid_at')[:10]

        # ── Dernières écritures ───────────────────────────────────────────────
        recent_entries = AccountingEntry.objects.select_related(
            'journal'
        ).order_by('-entry_date', '-created_at')[:15]

        ctx = {
            'today':                  today,
            'revenue_month':          revenue_month,
            'expenses_month':         expenses_month,
            'balance_month':          revenue_month - expenses_month,
            'pending_invoices_count': Invoice.objects.filter(status='pending').count(),
            'pending_amount':         pending_amount,
            'pending_invoices':       pending_inv,
            'unposted_expenses':      unposted_expenses,
            'recent_entries':         recent_entries,
        }
        return render(request, 'web/accountant_dashboard.html', ctx)

# ══════════════════════════════════════════════════════════════════════════════
# RH
# ══════════════════════════════════════════════════════════════════════════════

class PatientSelfDashboardView(PatientMixin, View):
    def get(self, request):
        from datetime import date

        today = date.today()
        user  = request.user

        # Récupérer le profil patient lié à l'utilisateur
        try:
            patient = Patient.objects.get(user=user)
        except Patient.DoesNotExist:
            patient = None

        if not patient:
            return render(request, 'web/patients/dashboard.html', {
                'today': today,
                'error': "Aucun profil patient lié à votre compte."
            })

        # Prochains RDV
        upcoming = Appointment.objects.filter(
            patient=patient,
            scheduled_at__date__gte=today,
            status__in=['pending', 'confirmed']
        ).order_by('scheduled_at')[:5]

        # Dernières consultations
        recent_consultations = Consultation.objects.filter(
            patient=patient
        ).select_related('doctor').order_by('-consulted_at')[:3]

        # Factures en attente
        pending_invoices = Invoice.objects.filter(
            patient=patient,
            status='pending'
        ).order_by('-created_at')[:5]

        # Ordonnances récentes
        from apps.prescriptions.models import Prescription
        recent_prescriptions = Prescription.objects.filter(
            consultation__patient=patient
        ).select_related('doctor').order_by('-created_at')[:3]

        ctx = {
            'today':                today,
            'patient':              patient,
            'upcoming':             upcoming,
            'upcoming_count':       upcoming.count(),
            'recent_consultations': recent_consultations,
            'pending_invoices':     pending_invoices,
            'pending_invoices_count': pending_invoices.count(),
            'recent_prescriptions': recent_prescriptions,
        }
        return render(request, 'web/patients/dashboard.html', ctx)


class PatientSelfAppointmentsView(PatientMixin, View):
    def get(self, request):
        try:
            patient = Patient.objects.get(user=request.user)
        except Patient.DoesNotExist:
            patient = None

        appointments = Appointment.objects.filter(
            patient=patient
        ).order_by('-scheduled_at') if patient else Appointment.objects.none()

        status = request.GET.get('status', '')
        if status:
            appointments = appointments.filter(status=status)

        return render(request, 'web/appointments/list.html', {
            'appointments': appointments,
            'patient':      patient,
        })


class PatientSelfInvoicesView(PatientMixin, View):
    def get(self, request):
        try:
            patient = Patient.objects.get(user=request.user)
        except Patient.DoesNotExist:
            patient = None

        invoices = Invoice.objects.filter(
            patient=patient
        ).order_by('-created_at') if patient else Invoice.objects.none()

        return render(request, 'web/invoices/list.html', {
            'invoices': invoices,
            'patient':  patient,
        })


class PatientSelfPrescriptionsView(PatientMixin, View):
    def get(self, request):
        from apps.prescriptions.models import Prescription

        try:
            patient = Patient.objects.get(user=request.user)
        except Patient.DoesNotExist:
            patient = None

        prescriptions = Prescription.objects.filter(
            consultation__patient=patient
        ).select_related('doctor', 'consultation').order_by(
            '-created_at'
        ) if patient else Prescription.objects.none()

        return render(request, 'web/patients/prescriptions.html', {
            'prescriptions': prescriptions,
            'patient':       patient,
        })
    



class HRDashboardView(HRMixin, View):
    def get(self, request):
        from datetime import date, timedelta
        from django.db.models import Sum
        from apps.hr.models import StaffProfile, LeaveRequest, HRDocument

        today = date.today()

        pending_docs = HRDocument.objects.filter(
            status='pending'
        ).select_related('employee').order_by('-created_at')[:10]

        pending_leave_list = LeaveRequest.objects.filter(
            status='pending'
        ).select_related('employee').order_by('start_date')[:8]

        absent_today = LeaveRequest.objects.filter(
            status='approved',
            start_date__lte=today,
            end_date__gte=today,
        ).count()

        expiring_contracts = StaffProfile.objects.filter(
            contract_type='cdd',
            end_date__range=[today, today + timedelta(days=30)],
            is_active=True,
        ).order_by('end_date')[:5]

        salary_mass = StaffProfile.objects.filter(
            is_active=True
        ).aggregate(total=Sum('base_salary'))['total'] or 0

        ctx = {
            'today':              today,
            'total_staff':        StaffProfile.objects.filter(is_active=True).count(),
            'pending_leaves':     LeaveRequest.objects.filter(status='pending').count(),
            'pending_docs_count': HRDocument.objects.filter(status='pending').count(),
            'absent_today':       absent_today,
            'salary_mass':        salary_mass,
            'pending_docs':       pending_docs,
            'pending_leave_list': pending_leave_list,
            'expiring_contracts': expiring_contracts,
        }
        return render(request, 'web/hr/dashboard.html', ctx)


class PatientListView(AllStaffMixin, ListView):
    model               = Patient
    template_name       = 'web/patients/list.html'
    context_object_name = 'patients'
    paginate_by         = 20

    def get_queryset(self):
        user = self.request.user
        role = getattr(user, 'role', '')

        # Médecin → seulement ses patients
        if role == 'doctor':
            patient_ids = Consultation.objects.filter(
                doctor=user).values_list('patient_id', flat=True).distinct()
            qs = Patient.objects.filter(pk__in=patient_ids, is_active=True)
        else:
            qs = Patient.objects.filter(is_active=True)

        q = self.request.GET.get('q')
        if q:
            qs = qs.filter(
                Q(first_name__icontains=q) | Q(last_name__icontains=q) |
                Q(reference__icontains=q)  | Q(phone__icontains=q)
            )
        commune = self.request.GET.get('commune')
        if commune:
            qs = qs.filter(commune=commune)
        return qs.order_by('-created_at')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['total']    = self.get_queryset().count()
        ctx['communes'] = Patient.objects.values_list(
            'commune', flat=True).distinct().order_by('commune')
        ctx['q']        = self.request.GET.get('q', '')
        return ctx


class PatientDetailView(AllStaffMixin, DetailView):
    model               = Patient
    template_name       = 'web/patients/detail.html'
    context_object_name = 'patient'

    def get(self, request, *args, **kwargs):
        patient = self.get_object()
        role    = getattr(request.user, 'role', '')
        # Médecin → seulement ses patients
        if role == 'doctor':
            has_access = Consultation.objects.filter(
                doctor=request.user, patient=patient).exists()
            if not has_access:
                return HttpResponseForbidden(
                    '<h2>Accès refusé</h2><p>Ce patient n\'est pas dans votre liste.</p>')
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        p   = self.object
        ctx['consultations'] = p.consultations.select_related(
            'doctor', 'vital_signs').order_by('-consulted_at')[:10]
        ctx['appointments']  = p.appointments.order_by('-scheduled_at')[:5]
        ctx['invoices']      = p.invoices.order_by('-created_at')[:5]
        return ctx


class PatientCreateView(AdminSecretaryMixin, View):
    template_name = 'web/patients/create.html'

    def get(self, request):
        return render(request, self.template_name)

    def post(self, request):
        try:
            patient = Patient.objects.create(
                first_name              = request.POST.get('first_name', ''),
                last_name               = request.POST.get('last_name', ''),
                date_of_birth           = request.POST.get('date_of_birth'),
                gender                  = request.POST.get('gender', ''),
                phone                   = request.POST.get('phone', ''),
                email                   = request.POST.get('email', ''),
                address                 = request.POST.get('address', ''),
                commune                 = request.POST.get('commune', ''),
                city                    = request.POST.get('city', 'Abidjan'),
                blood_type              = request.POST.get('blood_type', ''),
                chronic_diseases        = request.POST.get('chronic_diseases', ''),
                allergies               = request.POST.get('allergies', ''),
                emergency_contact_name  = request.POST.get('emergency_contact_name', ''),
                emergency_contact_phone = request.POST.get('emergency_contact_phone', ''),
                created_by              = request.user,
            )
            from django.contrib import messages
            messages.success(request, f'Patient {patient.full_name} créé.')
            return redirect('web:patient-detail', pk=patient.pk)
        except Exception as e:
            return render(request, self.template_name, {'error': str(e)})


# ══════════════════════════════════════════════════════════════════════════════
# ── Rendez-vous ───────────────────────════════════════════════════════════════
# ══════════════════════════════════════════════════════════════════════════════

class AppointmentListView(AllStaffMixin, ListView):
    model               = Appointment
    template_name       = 'web/appointments/list.html'
    context_object_name = 'appointments'
    paginate_by         = 20

    def get_queryset(self):
        user = self.request.user
        role = getattr(user, 'role', '')

        if role == 'doctor':
            qs = Appointment.objects.filter(doctor=user)

        elif role == 'agent':
            try:
                from apps.agents.models import AgentProfile  # ← corrigé
                agent_profile = AgentProfile.objects.get(user=user)
                qs = Appointment.objects.filter(agent=agent_profile)
            except Exception as e:
                print("Erreur agent:", e)
                qs = Appointment.objects.none()

        else:
            qs = Appointment.objects.all()

        qs = qs.select_related('patient', 'doctor').order_by('-scheduled_at')

        status = self.request.GET.get('status')
        if status:
            qs = qs.filter(status=status)

        date_filter = self.request.GET.get('date')
        if date_filter:
            qs = qs.filter(scheduled_at__date=date_filter)

        return qs


class AppointmentCreateView(LoginRequiredMixin, View):
    template_name = 'web/appointments/create.html'
    login_url = '/login/'

    def _allowed(self, user):
        return getattr(user, 'role', '') in ['admin', 'secretary', 'patient']

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('web:login')
        if not self._allowed(request.user):
            return render(request, 'web/errors/access_denied.html', status=403)
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        from apps.accounts.models import User
        role = getattr(request.user, 'role', '')

        # Patient — son profil est déjà connu
        if role == 'patient':
            try:
                patient = Patient.objects.get(user=request.user)
            except Patient.DoesNotExist:
                patient = None
            return render(request, self.template_name, {
                'patient_self': patient,   # ← profil pré-rempli
                'doctors': User.objects.filter(role='doctor'),
                'is_patient_booking': True,
            })

        # Admin / secrétaire — choisit le patient
        return render(request, self.template_name, {
            'patients': Patient.objects.filter(is_active=True).order_by('last_name'),
            'doctors':  User.objects.filter(role='doctor'),
        })

    def post(self, request):
        import datetime
        from apps.accounts.models import User
        role = getattr(request.user, 'role', '')

        try:
            date_str = request.POST.get('date', '')
            time_str = request.POST.get('time', '')
            scheduled_at = datetime.datetime.strptime(
                f"{date_str} {time_str}", "%Y-%m-%d %H:%M")

            # Patient — utilise son propre profil
            if role == 'patient':
                patient = Patient.objects.get(user=request.user)
            else:
                patient_id = request.POST.get('patient')
                patient = Patient.objects.get(pk=patient_id)

            doctor_id = request.POST.get('doctor') or None

            appt = Appointment.objects.create(
                patient      = patient,
                doctor_id    = doctor_id,
                appt_type    = request.POST.get('appt_type', 'teleconsult'),
                scheduled_at = scheduled_at,
                duration_min = int(request.POST.get('duration_min', 30)),
                notes        = request.POST.get('notes', ''),
                status       = Appointment.PENDING,
            )

            messages.success(request,
                f'Rendez-vous créé pour {appt.patient.full_name}.')

            # Redirection selon le rôle
            if role == 'patient':
                return redirect('web:patient-self-appointments')
            return redirect('web:appointments')

        except Exception as e:
            if role == 'patient':
                try:
                    patient_self = Patient.objects.get(user=request.user)
                except Patient.DoesNotExist:
                    patient_self = None
                return render(request, self.template_name, {
                    'patient_self':      patient_self,
                    'doctors':           User.objects.filter(role='doctor'),
                    'is_patient_booking': True,
                    'error':             str(e),
                })
            return render(request, self.template_name, {
                'patients': Patient.objects.filter(is_active=True).order_by('last_name'),
                'doctors':  User.objects.filter(role='doctor'),
                'error':    str(e),
            })


class AppointmentAssignView(AdminSecretaryMixin, View):
    template_name = 'web/appointments/assign.html'

    def _get_context(self, appointment):
        from apps.doctors.models import DoctorProfile, Specialty
        from apps.agents.models import AgentProfile

        # ✅ Filtrer selon le type de médecin demandé par le patient
        doctors_qs = DoctorProfile.objects.filter(
            is_active=True,
            doctor_type=appointment.doctor_type,
        ).prefetch_related('specialties', 'availabilities', 'user')

        # ✅ Filtrer aussi par spécialité si demandée
        if appointment.specialty:
            doctors_qs = doctors_qs.filter(specialties=appointment.specialty)

        return {
            'appointment':      appointment,
            'doctors':          doctors_qs,
            'agents':           AgentProfile.objects.filter(
                is_active=True).prefetch_related('availabilities', 'user'),
            'specialties':      Specialty.objects.filter(is_active=True),
            'is_international': appointment.doctor_type == 'international',
            'doctor_type_label': appointment.get_doctor_type_display(),
        }

    def get(self, request, pk):
        appointment = get_object_or_404(
            Appointment.objects.select_related(
                'patient', 'doctor_profile', 'agent', 'specialty'), pk=pk)
        return render(request, self.template_name, self._get_context(appointment))

    def post(self, request, pk):
        from django.utils import timezone as tz
        try:
            appointment       = get_object_or_404(Appointment, pk=pk)
            doctor_profile_id = request.POST.get('doctor_profile')
            agent_id          = request.POST.get('agent')
            new_scheduled_at  = request.POST.get('new_scheduled_at')
            new_status        = request.POST.get('status', appointment.status)

            if doctor_profile_id:
                from apps.doctors.models import DoctorProfile
                doc_profile = DoctorProfile.objects.get(pk=doctor_profile_id)
                appointment.doctor_profile = doc_profile
                appointment.doctor         = doc_profile.user
                appointment.assigned_at    = tz.now()
                appointment.assigned_by    = request.user

            if agent_id:
                from apps.agents.models import AgentProfile
                appointment.agent = AgentProfile.objects.get(pk=agent_id)

            appointment.set_fee_from_config()

            if new_scheduled_at:
                from datetime import datetime
                appointment.scheduled_at = datetime.fromisoformat(new_scheduled_at)

            appointment.status = new_status
            appointment.save()

            from django.contrib import messages
            messages.success(request, 'Attribution mise à jour avec succès.')
            return redirect('web:appointments')
        except Exception as e:
            appointment = get_object_or_404(Appointment, pk=pk)
            ctx = self._get_context(appointment)
            ctx['error'] = str(e)
            return render(request, self.template_name, ctx)


# ══════════════════════════════════════════════════════════════════════════════
# ── Consultations ─────────────────────════════════════════════════════════════
# ══════════════════════════════════════════════════════════════════════════════

class ConsultationListView(AllStaffMixin, ListView):
    model               = Consultation
    template_name       = 'web/consultations/list.html'
    context_object_name = 'consultations'
    paginate_by         = 20

    def get_queryset(self):
        user = self.request.user
        role = getattr(user, 'role', '')
        qs   = Consultation.objects.select_related(
            'patient', 'doctor', 'vital_signs').order_by('-consulted_at')
        # Médecin → seulement ses consultations
        if role == 'doctor':
            qs = qs.filter(doctor=user)
        # Secrétaire → accès lecture mais pas création
        return qs


class ConsultationDetailView(AllStaffMixin, DetailView):
    model               = Consultation
    template_name       = 'web/consultations/detail.html'
    context_object_name = 'consultation'

    def get(self, request, *args, **kwargs):
        consultation = self.get_object()
        role = getattr(request.user, 'role', '')
        # Médecin → seulement ses consultations
        if role == 'doctor' and consultation.doctor != request.user:
            return HttpResponseForbidden('<h2>Accès refusé</h2>')
        return super().get(request, *args, **kwargs)


class ConsultationCreateView(DoctorOrAdminMixin, View):
    """Seuls médecin et admin peuvent créer une consultation."""
    template_name = 'web/consultations/create.html'

    def get(self, request):
        user = request.user
        role = getattr(user, 'role', '')
        # Médecin → seulement ses patients
        if role == 'doctor':
            patient_ids = Consultation.objects.filter(
                doctor=user).values_list('patient_id', flat=True)
            # + patients avec RDV confirmé attribué à ce médecin
            appt_patient_ids = Appointment.objects.filter(
                doctor=user, status='confirmed'
            ).values_list('patient_id', flat=True)
            all_ids = set(list(patient_ids) + list(appt_patient_ids))
            patients = Patient.objects.filter(
                pk__in=all_ids, is_active=True).order_by('last_name')
        else:
            patients = Patient.objects.filter(
                is_active=True).order_by('last_name')
        return render(request, self.template_name, {'patients': patients})

    def post(self, request):
        from apps.consultations.models import VitalSigns
        try:
            patient_id = request.POST.get('patient')
            patient    = get_object_or_404(Patient, pk=patient_id)

            # ✅ Hiérarchie : vérifier RDV confirmé
            has_confirmed_appt = Appointment.objects.filter(
                patient=patient, status='confirmed').exists()
            if not has_confirmed_appt:
                patients = Patient.objects.filter(
                    is_active=True).order_by('last_name')
                return render(request, self.template_name, {
                    'patients': patients,
                    'error': f'Aucun rendez-vous confirmé pour {patient.full_name}. '
                             f'Une consultation nécessite un RDV confirmé.',
                })

            vitals = VitalSigns.objects.create(
                systolic_bp   = request.POST.get('systolic_bp')   or None,
                diastolic_bp  = request.POST.get('diastolic_bp')  or None,
                heart_rate    = request.POST.get('heart_rate')    or None,
                spo2          = request.POST.get('spo2')          or None,
                temperature   = request.POST.get('temperature')   or None,
                blood_glucose = request.POST.get('blood_glucose') or None,
                weight_kg     = request.POST.get('weight_kg')     or None,
                height_cm     = request.POST.get('height_cm')     or None,
            )
            consultation = Consultation.objects.create(
                patient         = patient,
                doctor          = request.user,
                vital_signs     = vitals,
                chief_complaint = request.POST.get('chief_complaint', ''),
                clinical_notes  = request.POST.get('clinical_notes', ''),
                diagnosis       = request.POST.get('diagnosis', ''),
                treatment_plan  = request.POST.get('treatment_plan', ''),
            )
            from django.contrib import messages
            messages.success(request, f'Consultation {consultation.reference} enregistrée.')
            return redirect('web:consultation-detail', pk=consultation.pk)
        except Exception as e:
            patients = Patient.objects.filter(is_active=True).order_by('last_name')
            return render(request, self.template_name,
                          {'patients': patients, 'error': str(e)})


class ConsultationFromAppointmentView(DoctorOrAdminMixin, View):
    """Créer une consultation depuis un RDV."""
    template_name = 'web/consultations/create.html'

    def get(self, request, pk):
        from apps.consultations.models import VitalSigns
        appointment = get_object_or_404(Appointment, pk=pk)
        patients    = Patient.objects.filter(is_active=True).order_by('last_name')
        return render(request, self.template_name, {
            'patients':         patients,
            'appointment':      appointment,
            'selected_patient': appointment.patient,
        })

    def post(self, request, pk):
        from apps.consultations.models import VitalSigns
        appointment = get_object_or_404(Appointment, pk=pk)
        try:
            patient_id = request.POST.get('patient')
            patient    = get_object_or_404(Patient, pk=patient_id)

            vitals = VitalSigns.objects.create(
                systolic_bp   = request.POST.get('systolic_bp')   or None,
                diastolic_bp  = request.POST.get('diastolic_bp')  or None,
                heart_rate    = request.POST.get('heart_rate')    or None,
                spo2          = request.POST.get('spo2')          or None,
                temperature   = request.POST.get('temperature')   or None,
                blood_glucose = request.POST.get('blood_glucose') or None,
                weight_kg     = request.POST.get('weight_kg')     or None,
                height_cm     = request.POST.get('height_cm')     or None,
            )
            consultation = Consultation.objects.create(
                patient         = patient,
                doctor          = request.user,
                vital_signs     = vitals,
                chief_complaint = request.POST.get('chief_complaint', ''),
                clinical_notes  = request.POST.get('clinical_notes', ''),
                diagnosis       = request.POST.get('diagnosis', ''),
                treatment_plan  = request.POST.get('treatment_plan', ''),
            )
            appointment.status = 'done'
            appointment.save()

            from django.contrib import messages
            messages.success(request, f'Consultation {consultation.reference} enregistrée.')
            return redirect('web:consultation-detail', pk=consultation.pk)
        except Exception as e:
            patients = Patient.objects.filter(is_active=True).order_by('last_name')
            return render(request, self.template_name, {
                'patients':    patients,
                'appointment': appointment,
                'error':       str(e),
            })


class ConsultationsByPatientView(LoginRequiredMixin, View):
    """AJAX — consultations d'un patient sans facture."""
    login_url = '/login/'

    def get(self, request):
        from django.http import JsonResponse
        patient_id = request.GET.get('patient')
        if not patient_id:
            return JsonResponse([], safe=False)
        consultations = Consultation.objects.filter(
            patient_id=patient_id,
            invoice__isnull=True,
        ).order_by('-consulted_at').values('id', 'reference', 'chief_complaint')
        return JsonResponse(list(consultations), safe=False)


# ══════════════════════════════════════════════════════════════════════════════
# ── Prescriptions ─────────────────────════════════════════════════════════════
# ══════════════════════════════════════════════════════════════════════════════

class PrescriptionDetailView(DoctorOrAdminMixin, DetailView):
    model               = Prescription
    template_name       = 'web/prescriptions/detail.html'
    context_object_name = 'prescription'

    def get(self, request, *args, **kwargs):
        prescription = self.get_object()
        role = getattr(request.user, 'role', '')
        if role == 'doctor' and prescription.doctor != request.user:
            return HttpResponseForbidden('<h2>Accès refusé</h2>')
        return super().get(request, *args, **kwargs)


class PrescriptionCreateView(DoctorOrAdminMixin, View):
    """
    Créer une ordonnance — médecin seulement.
    ✅ Hiérarchie : nécessite une consultation existante.
    """
    template_name = 'web/prescriptions/create.html'

    def get(self, request):
        user = request.user
        role = getattr(user, 'role', '')
        if role == 'doctor':
            # Consultations du médecin sans ordonnance
            consultations = Consultation.objects.filter(
                doctor=user
            ).exclude(
                prescription__isnull=False
            ).select_related('patient').order_by('-consulted_at')
        else:
            consultations = Consultation.objects.exclude(
                prescription__isnull=False
            ).select_related('patient').order_by('-consulted_at')

        return render(request, self.template_name,
                      {'consultations': consultations})

    def post(self, request):
        from apps.prescriptions.models import PrescriptionItem
        try:
            consultation_id = request.POST.get('consultation')
            consultation    = get_object_or_404(Consultation, pk=consultation_id)

            # ✅ Hiérarchie : ordonnance liée à une consultation
            if hasattr(consultation, 'prescription'):
                return render(request, self.template_name, {
                    'consultations': Consultation.objects.filter(
                        doctor=request.user).exclude(prescription__isnull=False),
                    'error': 'Cette consultation a déjà une ordonnance.',
                })

            # Médecin → seulement ses consultations
            role = getattr(request.user, 'role', '')
            if role == 'doctor' and consultation.doctor != request.user:
                return HttpResponseForbidden('<h2>Accès refusé</h2>')

            prescription = Prescription.objects.create(
                consultation = consultation,
                doctor       = request.user,
                instructions = request.POST.get('instructions', ''),
                valid_until  = request.POST.get('valid_until') or None,
            )

            # Items de l'ordonnance
            medications = request.POST.getlist('medication[]')
            dosages     = request.POST.getlist('dosage[]')
            durations   = request.POST.getlist('duration[]')
            for med, dos, dur in zip(medications, dosages, durations):
                if med:
                    PrescriptionItem.objects.create(
                        prescription = prescription,
                        medication   = med,
                        dosage       = dos,
                        duration     = dur,
                    )

            from django.contrib import messages
            messages.success(request,
                f'Ordonnance {prescription.reference} créée.')
            return redirect('web:prescription-detail', pk=prescription.pk)
        except Exception as e:
            role = getattr(request.user, 'role', '')
            consultations = Consultation.objects.filter(
                doctor=request.user if role == 'doctor' else Consultation.objects.all()
            ).exclude(prescription__isnull=False)
            return render(request, self.template_name,
                          {'consultations': consultations, 'error': str(e)})


# ══════════════════════════════════════════════════════════════════════════════
# ── Factures ──────────────────────────════════════════════════════════════════
# ══════════════════════════════════════════════════════════════════════════════

class InvoiceListView(AccountingAccessMixin, ListView):
    """Secrétaire et admin seulement."""
    model               = Invoice
    template_name       = 'web/invoices/list.html'
    context_object_name = 'invoices'
    paginate_by         = 20

    def get_queryset(self):
        qs = Invoice.objects.select_related('patient').order_by('-created_at')
        status = self.request.GET.get('status')
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['total_pending'] = Invoice.objects.filter(status='pending').count()
        ctx['total_paid']    = Invoice.objects.filter(status='paid').count()
        return ctx


class InvoiceDetailView(AccountingAccessMixin, View):
    template_name = 'web/invoices/detail.html'

    def get(self, request, pk):
        invoice = get_object_or_404(
            Invoice.objects.select_related('patient', 'consultation').prefetch_related('items'),
            pk=pk
        )
        # Récupérer toutes les écritures liées (vente + encaissement)
        accounting_entries = AccountingEntry.objects.filter(
            source_id=str(invoice.id),
            source_module__in=['invoice', 'invoice_payment'],
        ).prefetch_related('lines__account').order_by('entry_date', 'created_at')

        # Aperçu comptable théorique pour factures en attente
        accounting_preview = []
        if invoice.status == 'pending':
            from decimal import Decimal
            ttc = Decimal(str(invoice.total))
            ht  = Decimal(str(invoice.subtotal))
            tva = Decimal(str(invoice.tax_amount))
            accounting_preview = [
                {'num': '411', 'name': 'Clients / Patients', 'amount': ttc, 'side': 'debit'},
                {'num': '701', 'name': 'Prestations médicales', 'amount': ht, 'side': 'credit'},
                {'num': '443', 'name': 'TVA collectée', 'amount': tva, 'side': 'credit'},
            ]

        return render(request, self.template_name, {
            'invoice':            invoice,
            'accounting_entries': accounting_entries,
            'accounting_preview': accounting_preview,
        })

    def post(self, request, pk):
        invoice = get_object_or_404(Invoice, pk=pk)
        action  = request.POST.get('action')

        if action == 'mark_paid':
            # 1. Marquer payée
            invoice.status         = Invoice.PAID
            invoice.paid_at        = timezone.now()
            invoice.payment_method = request.POST.get('payment_method', 'mobile_money')
            invoice.save()

            # 2. Écriture comptable automatique
            try:
                e1, e2 = generate_invoice_accounting_entry(invoice, user=request.user)
                messages.success(
                    request,
                    f'Facture {invoice.reference} payée. '
                    f'Écritures : {e1.entry_number} + {e2.entry_number}.'
                )
            except Exception as e:
                messages.warning(
                    request,
                    f'Facture payée. ⚠ Comptabilisation auto échouée : {e}. '
                    f'Utilisez "Comptabiliser maintenant" ou saisissez manuellement.'
                )

            # 3. Notification patient
            try:
                from apps.notifications.firebase import notify_invoice_paid
                notify_invoice_paid(invoice)
            except Exception:
                pass

        elif action == 'post_accounting':
            # Comptabiliser manuellement une facture déjà payée
            try:
                e1, e2 = generate_invoice_accounting_entry(invoice, user=request.user)
                messages.success(request,
                    f'Écritures générées : {e1.entry_number} + {e2.entry_number}.')
            except Exception as e:
                messages.error(request, f'Erreur : {e}')

        elif action == 'cancel':
            invoice.status = Invoice.CANCELLED
            invoice.save()
            messages.warning(request, f'Facture {invoice.reference} annulée.')

        elif action == 'mark_pending':
            invoice.status  = Invoice.PENDING
            invoice.paid_at = None
            invoice.save()
            messages.info(request, f'Facture remise en attente.')

        return redirect('web:invoice-detail', pk=pk)


class InvoiceCreateView(AccountingAccessMixin, View):
    template_name = 'web/invoices/create.html'

    PRESET_ITEMS = [
        {'label': 'Consultation médicale',   'price': 15000},
        {'label': 'Téléconsultation',        'price': 12000},
        {'label': 'Visite à domicile',       'price': 25000},
        {'label': 'Prise de signes vitaux',  'price': 5000},
        {'label': 'Ordonnance électronique', 'price': 2000},
        {'label': 'Frais de dossier',        'price': 3000},
        {'label': 'Suivi mensuel',           'price': 8000},
        {'label': 'Analyse glycémie',        'price': 5000},
    ]

    def get(self, request):
        import json
        selected_patient = request.GET.get('patient', '')
        consultations = []
        if selected_patient:
            consultations = Consultation.objects.filter(
                patient_id=selected_patient
            ).exclude(invoice__isnull=False).order_by('-consulted_at')
        return render(request, self.template_name, {
            'patients':          Patient.objects.filter(is_active=True).order_by('last_name'),
            'consultations':     consultations,
            'selected_patient':  selected_patient,
            'preset_items':      self.PRESET_ITEMS,
            'preset_items_json': json.dumps(self.PRESET_ITEMS),
        })

    def post(self, request):
        import json
        from apps.invoices.models import Invoice, InvoiceItem
        try:
            patient_id      = request.POST.get('patient')
            consultation_id = request.POST.get('consultation')
            descriptions    = request.POST.getlist('description[]')
            quantities      = request.POST.getlist('quantity[]')
            prices          = request.POST.getlist('unit_price[]')

            invoice = Invoice.objects.create(
                patient      = get_object_or_404(Patient, pk=patient_id),
                consultation = get_object_or_404(Consultation, pk=consultation_id),
                tax_rate     = float(request.POST.get('tax_rate', 18)),
                discount     = float(request.POST.get('discount', 0)),
                due_date     = request.POST.get('due_date') or None,
                notes        = request.POST.get('notes', ''),
                status       = Invoice.PENDING,
            )
            for i, (desc, qty, price) in enumerate(zip(descriptions, quantities, prices)):
                if desc and price:
                    InvoiceItem.objects.create(
                        invoice     = invoice,
                        description = desc,
                        quantity    = int(qty) if qty else 1,
                        unit_price  = float(price),
                        order       = i,
                    )
            try:
                from apps.notifications.firebase import notify_invoice_issued
                notify_invoice_issued(invoice)
            except Exception:
                pass

            from django.contrib import messages
            messages.success(request, f'Facture {invoice.reference} émise.')
            return redirect('web:invoice-detail', pk=invoice.pk)
        except Exception as e:
            import json
            return render(request, self.template_name, {
                'patients':          Patient.objects.filter(is_active=True).order_by('last_name'),
                'preset_items':      self.PRESET_ITEMS,
                'preset_items_json': json.dumps(self.PRESET_ITEMS),
                'error':             str(e),
            })


# ══════════════════════════════════════════════════════════════════════════════
# ── Configuration ─────────────────────════════════════════════════════════════
# ══════════════════════════════════════════════════════════════════════════════

class PricingConfigView(AdminOnlyMixin, View):
    """Configuration des tarifs — admin seulement."""
    template_name = 'web/config/pricing.html'

    def _get_config(self):
        from apps.config.models import PricingConfig
        return PricingConfig.get_config()

    # Dans PricingConfigView._tarifs()
    def _tarifs(self, config):
        return [
            ('Médecin local',         config.local_fee),
            ('Médecin international', config.international_fee),
            ('Frais de déplacement',  config.travel_fee),
            ('Signes vitaux',         config.vitals_fee),
            ('Ordonnance',            config.prescription_fee),
            ('Frais de dossier',      config.dossier_fee),
        ]


    def get(self, request):
        config = self._get_config()
        return render(request, self.template_name,
                      {'config': config, 'tarifs': self._tarifs(config)})

    def post(self, request):
        try:
                # Dans PricingConfigView.post — remplacer la liste des champs
            config = self._get_config()
            for f in ['local_fee', 'international_fee', 'travel_fee',
                    'vitals_fee', 'prescription_fee', 'dossier_fee', 'tax_rate']:
                val = request.POST.get(f)
                if val:
                    setattr(config, f, float(val))

            # config.updated_by = request.user.full_name
            config.updated_by = request.user.get_full_name() or request.user.email
            config.save()
            return render(request, self.template_name, {
                'config': config, 'tarifs': self._tarifs(config), 'success': True
            })
        except Exception as e:
            config = self._get_config()
            return render(request, self.template_name,
                          {'config': config, 'error': str(e)})


# ══════════════════════════════════════════════════════════════════════════════
# ── Produits ──────────────────────────════════════════════════════════════════
# ══════════════════════════════════════════════════════════════════════════════

class ProductListView(AdminSecretaryMixin, TemplateView):
    template_name = 'web/products/list.html'



class TrackingDashboardView(AllStaffMixin, TemplateView):
    """Suivi en temps réel des agents terrain."""
    template_name = 'web/tracking/tracking_dashboard.html'

    def get_context_data(self, **kwargs):
        ctx  = super().get_context_data(**kwargs)
        role = getattr(self.request.user, 'role', '')

        # Médecin → seulement ses patients en déplacement
        if role == 'doctor':
            ctx['doctor_filter'] = self.request.user.pk
        return ctx
    







# ══════════════════════════════════════════════════════════════════════════════
# MODULE COMPTABILITÉ
# ══════════════════════════════════════════════════════════════════════════════

# class AccountingDashboardView(LoginRequiredMixin, View):
#     """Tableau de bord comptabilité — revenus, dépenses, bilan"""

#     def get(self, request):
#         today = date.today()
#         month_start = today.replace(day=1)
#         year_start  = today.replace(month=1, day=1)

#         # ── Revenus (factures payées) ──────────────────────────────────────
#         invoices_paid_month = Invoice.objects.filter(
#             status='paid',
#             paid_at__gte=month_start
#         )
#         revenue_month = invoices_paid_month.aggregate(
#             total=Sum('items__unit_price')
#         )['total'] or 0

#         revenue_year = Invoice.objects.filter(
#             status='paid',
#             paid_at__year=today.year
#         ).aggregate(total=Sum('items__unit_price'))['total'] or 0

#         # ── Dépenses ──────────────────────────────────────────────────────
#         expenses_month = Expense.objects.filter(
#             expense_date__gte=month_start,
#             status__in=['validated', 'paid']
#         ).aggregate(total=Sum('amount'))['total'] or 0

#         expenses_year = Expense.objects.filter(
#             expense_date__year=today.year,
#             status__in=['validated', 'paid']
#         ).aggregate(total=Sum('amount'))['total'] or 0

#         # ── Solde ─────────────────────────────────────────────────────────
#         balance_month = float(revenue_month) - float(expenses_month)
#         balance_year  = float(revenue_year)  - float(expenses_year)

#         # ── Factures en attente ───────────────────────────────────────────
#         pending_invoices = Invoice.objects.filter(status='pending')
#         pending_amount   = pending_invoices.aggregate(
#             total=Sum('items__unit_price')
#         )['total'] or 0

#         # ── Dernières dépenses ────────────────────────────────────────────
#         recent_expenses = Expense.objects.select_related(
#             'category', 'created_by'
#         ).order_by('-created_at')[:8]

#         # ── Dépenses par catégorie ce mois ────────────────────────────────
#         expenses_by_category = Expense.objects.filter(
#             expense_date__gte=month_start,
#             status__in=['validated', 'paid']
#         ).values(
#             'category__name', 'category__color', 'category__icon'
#         ).annotate(total=Sum('amount')).order_by('-total')

#         # ── Revenus 6 derniers mois ───────────────────────────────────────
#         monthly_data = []
#         for i in range(5, -1, -1):
#             d = today.replace(day=1) - timedelta(days=i * 30)
#             m_start = d.replace(day=1)
#             m_end   = d.replace(day=calendar.monthrange(d.year, d.month)[1])
#             rev = Invoice.objects.filter(
#                 status='paid', paid_at__date__gte=m_start, paid_at__date__lte=m_end
#             ).aggregate(t=Sum('items__unit_price'))['t'] or 0
#             exp = Expense.objects.filter(
#                 expense_date__gte=m_start, expense_date__lte=m_end,
#                 status__in=['validated', 'paid']
#             ).aggregate(t=Sum('amount'))['t'] or 0
#             MONTHS_FR = ['Jan','Fév','Mar','Avr','Mai','Jun',
#                          'Jul','Aoû','Sep','Oct','Nov','Déc']
#             monthly_data.append({
#                 'label':    MONTHS_FR[d.month - 1],
#                 'revenue':  float(rev),
#                 'expenses': float(exp),
#                 'balance':  float(rev) - float(exp),
#             })

#         ctx = {
#             'revenue_month':        revenue_month,
#             'revenue_year':         revenue_year,
#             'expenses_month':       expenses_month,
#             'expenses_year':        expenses_year,
#             'balance_month':        balance_month,
#             'balance_year':         balance_year,
#             'pending_invoices_count': pending_invoices.count(),
#             'pending_amount':       pending_amount,
#             'recent_expenses':      recent_expenses,
#             'expenses_by_category': expenses_by_category,
#             'monthly_data':         monthly_data,
#             'today':                today,
#         }
#         return render(request, 'web/accounting/dashboard.html', ctx)


class ExpenseListView(AccountingAccessMixin, ListView):
    template_name = 'web/accounting/expense_list.html'
    context_object_name = 'expenses'
    paginate_by = 20

    def get_queryset(self):
        qs = Expense.objects.select_related('category', 'created_by', 'validated_by')
        q      = self.request.GET.get('q', '')
        status = self.request.GET.get('status', '')
        cat    = self.request.GET.get('category', '')
        month  = self.request.GET.get('month', '')
        if q:
            qs = qs.filter(Q(label__icontains=q) | Q(reference__icontains=q))
        if status:
            qs = qs.filter(status=status)
        if cat:
            qs = qs.filter(category_id=cat)
        if month:
            try:
                y, m = month.split('-')
                qs = qs.filter(expense_date__year=y, expense_date__month=m)
            except Exception:
                pass
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['categories'] = ExpenseCategory.objects.filter(is_active=True)
        ctx['total_filtered'] = self.get_queryset().aggregate(
            t=Sum('amount'))['t'] or 0
        return ctx

class ExpenseCreateView(AccountingAccessMixin, View):

    def _get_context(self):
        return {
            'categories': ExpenseCategory.objects.filter(is_active=True),
            'suppliers':  ThirdParty.objects.filter(
                              third_party_type='supplier',
                              is_active=True
                          ).order_by('name'),
        }

    def get(self, request):
        return render(request, 'web/accounting/expense_form.html', self._get_context())

    def post(self, request):
        try:
            expense = Expense(
                label          = request.POST['label'],
                amount         = request.POST['amount'],
                expense_date   = request.POST['expense_date'],
                status         = request.POST.get('status', 'draft'),
                payment_method = request.POST.get('payment_method', 'cash'),
                description    = request.POST.get('description', ''),
                notes          = request.POST.get('notes', ''),
                created_by     = request.user,
            )
            if request.POST.get('category'):
                expense.category_id = request.POST['category']

            # ← NOUVEAU : fournisseur
            if request.POST.get('supplier'):
                expense.supplier_id = request.POST['supplier']

            if request.FILES.get('receipt'):
                expense.receipt = request.FILES['receipt']

            expense.save()
            messages.success(request, f'Dépense {expense.reference} créée.')
            return redirect('web:expense-list')

        except Exception as e:
            ctx = self._get_context()
            ctx['error'] = str(e)
            ctx['data']  = request.POST
            return render(request, 'web/accounting/expense_form.html', ctx)



class ExpenseDetailView(AccountingAccessMixin, View):

    def get(self, request, pk):
        expense = get_object_or_404(
            Expense.objects.select_related('category', 'category__account',
                                           'created_by', 'validated_by'),
            pk=pk
        )
        accounting_entry = AccountingEntry.objects.filter(
            source_module='expense',
            source_id=str(expense.id),
        ).prefetch_related('lines__account').first()

        return render(request, 'web/accounting/expense_detail.html', {
            'expense':          expense,
            'accounting_entry': accounting_entry,
        })

    def post(self, request, pk):
        expense = get_object_or_404(Expense, pk=pk)
        action  = request.POST.get('action')

        if action == 'validate':
            expense.status       = Expense.VALIDATED
            expense.validated_by = request.user
            expense.save()
            messages.success(request, f'Dépense {expense.reference} validée.')

        elif action == 'pay':
            # 1. Marquer payée
            expense.status  = Expense.PAID
            expense.paid_at = timezone.now()
            if request.POST.get('payment_method'):
                expense.payment_method = request.POST.get('payment_method')
            expense.save()

            # 2. Écriture comptable automatique
            try:
                entry = generate_expense_accounting_entry(expense, user=request.user)
                messages.success(
                    request,
                    f'Dépense {expense.reference} payée. '
                    f'Écriture : {entry.entry_number}.'
                )
            except Exception as e:
                messages.warning(
                    request,
                    f'Dépense payée. ⚠ Comptabilisation auto échouée : {e}.'
                )

        elif action == 'post_accounting':
            try:
                entry = generate_expense_accounting_entry(expense, user=request.user)
                messages.success(request, f'Écriture générée : {entry.entry_number}.')
            except Exception as e:
                messages.error(request, f'Erreur : {e}')

        elif action == 'cancel':
            expense.status = Expense.CANCELLED
            expense.save()
            messages.warning(request, f'Dépense {expense.reference} annulée.')

        return redirect('web:expense-detail', pk=pk)


class SalaryListView(LoginRequiredMixin, ListView):
    template_name = 'web/accounting/salary_list.html'
    context_object_name = 'salaries'
    paginate_by = 20

    def get_queryset(self):
        return SalaryPayment.objects.select_related('employee', 'created_by')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        today = date.today()
        ctx['total_month'] = SalaryPayment.objects.filter(
            period_month=today.month,
            period_year=today.year
        ).aggregate(t=Sum('net_amount'))['t'] or 0
        return ctx


# ══════════════════════════════════════════════════════════════════════════════
# MODULE PERSONNEL (RH)
# ══════════════════════════════════════════════════════════════════════════════

class HRDashboardView(LoginRequiredMixin, View):
    """Tableau de bord RH"""
    def get(self, request):
        today = date.today()

        # Stats globales
        total_staff  = StaffProfile.objects.filter(status='active').count()
        doctors      = User.objects.filter(role='doctor', is_active=True).count()
        agents       = User.objects.filter(role='agent',  is_active=True).count()
        secretaries  = User.objects.filter(role='secretary', is_active=True).count()

        # Congés en attente
        pending_leaves = LeaveRequest.objects.filter(status='pending').count()

        # Congés en cours aujourd'hui
        active_leaves = LeaveRequest.objects.filter(
            status='approved',
            start_date__lte=today,
            end_date__gte=today
        ).select_related('employee')

        # Contrats qui expirent dans 30 jours
        expiring_soon = StaffProfile.objects.filter(
            end_date__gte=today,
            end_date__lte=today + timedelta(days=30),
            status='active'
        ).select_related('user')

        # Dernières demandes de congé
        recent_leaves = LeaveRequest.objects.select_related(
            'employee', 'reviewed_by'
        ).order_by('-created_at')[:8]

        # Masse salariale du mois
        current_month_salaries = SalaryPayment.objects.filter(
            period_month=today.month,
            period_year=today.year
        ).aggregate(t=Sum('net_amount'))['t'] or 0

        # Personnel récemment ajouté
        recent_staff = StaffProfile.objects.select_related('user').order_by(
            '-created_at')[:5]

        ctx = {
            'total_staff':             total_staff,
            'doctors':                 doctors,
            'agents':                  agents,
            'secretaries':             secretaries,
            'pending_leaves':          pending_leaves,
            'active_leaves':           active_leaves,
            'expiring_soon':           expiring_soon,
            'recent_leaves':           recent_leaves,
            'current_month_salaries':  current_month_salaries,
            'recent_staff':            recent_staff,
            'today':                   today,
        }
        return render(request, 'web/hr/dashboard.html', ctx)


class StaffListView(HRAccessMixin, ListView):
    template_name = 'web/hr/staff_list.html'
    context_object_name = 'staff'
    paginate_by = 20

    def get_queryset(self):
        qs     = StaffProfile.objects.select_related('user')
        q      = self.request.GET.get('q', '')
        role   = self.request.GET.get('role', '')
        status = self.request.GET.get('status', 'active')
        if q:
            qs = qs.filter(
                Q(user__first_name__icontains=q) |
                Q(user__last_name__icontains=q)  |
                Q(employee_id__icontains=q)       |
                Q(job_title__icontains=q)
            )
        if role:
            qs = qs.filter(user__role=role)
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['total'] = self.get_queryset().count()
        return ctx


class StaffDetailView(HRAccessMixin, View):
    def get(self, request, pk):
        staff = get_object_or_404(StaffProfile.objects.select_related('user'), pk=pk)
        leaves = LeaveRequest.objects.filter(employee=staff.user).order_by('-created_at')[:5]
        salaries = SalaryPayment.objects.filter(employee=staff.user).order_by(
            '-period_year', '-period_month')[:6]
        ctx = {'staff': staff, 'leaves': leaves, 'salaries': salaries}
        return render(request, 'web/hr/staff_detail.html', ctx)

    def post(self, request, pk):
        """Mettre à jour le statut"""
        staff  = get_object_or_404(StaffProfile, pk=pk)
        action = request.POST.get('action')
        if action == 'activate':
            staff.status = 'active'
        elif action == 'suspend':
            staff.status = 'suspended'
        elif action == 'deactivate':
            staff.status = 'inactive'
        staff.save()
        messages.success(request, 'Statut mis à jour.')
        return redirect('web:staff-detail', pk=pk)


class StaffCreateView(HRAccessMixin, View):
    def get(self, request):
        # Utilisateurs sans profil RH
        existing_ids = StaffProfile.objects.values_list('user_id', flat=True)
        users = User.objects.exclude(id__in=existing_ids).filter(is_active=True)
        return render(request, 'web/hr/staff_form.html', {'users': users})

    def post(self, request):
        try:
            staff = StaffProfile(
                user_id       = request.POST['user'],
                job_title     = request.POST.get('job_title', ''),
                department    = request.POST.get('department', ''),
                contract_type = request.POST.get('contract_type', 'cdi'),
                base_salary   = request.POST.get('base_salary') or 0,
                phone_pro     = request.POST.get('phone_pro', ''),
                national_id   = request.POST.get('national_id', ''),
                cnps_number   = request.POST.get('cnps_number', ''),
                bank_name     = request.POST.get('bank_name', ''),
                bank_account  = request.POST.get('bank_account', ''),
                notes         = request.POST.get('notes', ''),
            )
            hire_date = request.POST.get('hire_date')
            if hire_date:
                staff.hire_date = hire_date
            end_date = request.POST.get('end_date')
            if end_date:
                staff.end_date = end_date
            staff.save()
            messages.success(request, f'Profil {staff.full_name} créé ({staff.employee_id}).')
            return redirect('web:staff-detail', pk=staff.pk)
        except Exception as e:
            existing_ids = StaffProfile.objects.values_list('user_id', flat=True)
            users = User.objects.exclude(id__in=existing_ids).filter(is_active=True)
            return render(request, 'web/hr/staff_form.html', {
                'error': str(e), 'users': users, 'data': request.POST
            })


class LeaveListView(HRAccessMixin, ListView):
    template_name = 'web/hr/leave_list.html'
    context_object_name = 'leaves'
    paginate_by = 20

    def get_queryset(self):
        qs     = LeaveRequest.objects.select_related('employee', 'reviewed_by')
        status = self.request.GET.get('status', '')
        if status:
            qs = qs.filter(status=status)
        return qs


class LeaveCreateView(HRAccessMixin, View):
    def get(self, request):
        staff = StaffProfile.objects.select_related('user').filter(status='active')
        return render(request, 'web/hr/leave_form.html', {'staff': staff})

    def post(self, request):
        try:
            leave = LeaveRequest(
                employee_id  = request.POST['employee'],
                leave_type   = request.POST['leave_type'],
                start_date   = request.POST['start_date'],
                end_date     = request.POST['end_date'],
                reason       = request.POST.get('reason', ''),
            )
            leave.save()
            messages.success(request, 'Demande de congé soumise.')
            return redirect('web:leave-list')
        except Exception as e:
            staff = StaffProfile.objects.select_related('user').filter(status='active')
            return render(request, 'web/hr/leave_form.html', {
                'error': str(e), 'staff': staff, 'data': request.POST
            })


class LeaveReviewView(HRAccessMixin, View):
    """Approuver ou refuser une demande de congé"""
    def post(self, request, pk):
        leave  = get_object_or_404(LeaveRequest, pk=pk)
        action = request.POST.get('action')
        if action == 'approve':
            leave.status      = 'approved'
            leave.reviewed_by = request.user
            leave.reviewed_at = timezone.now()
            leave.review_note = request.POST.get('note', '')
            leave.save()
            messages.success(request, f'Congé de {leave.employee.full_name} approuvé.')
        elif action == 'reject':
            leave.status      = 'rejected'
            leave.reviewed_by = request.user
            leave.reviewed_at = timezone.now()
            leave.review_note = request.POST.get('note', '')
            leave.save()
            messages.warning(request, f'Congé de {leave.employee.full_name} refusé.')
        return redirect('web:leave-list')



# ── WeasyPrint (installer : pip install weasyprint) ───────────────────────────
try:
    from weasyprint import HTML, CSS
    WEASYPRINT_AVAILABLE = True
except ImportError:
    WEASYPRINT_AVAILABLE = False




# ── Utilitaire : infos entreprise ─────────────────────────────────────────────
def _get_company_info():
    """Récupère les infos entreprise depuis PricingConfig"""
    try:
        from apps.config.models import PricingConfig
        config = PricingConfig.get_config()
        return {
            'name':    config.company_name,
            'address': config.company_address,
            'phone':   config.company_phone,
            'email':   config.company_email,
            'tax_id':  config.company_tax_id,
            'rccm':    config.company_rccm,
        }
    except Exception:
        return {
            'name':    'Comitas e-Health',
            'address': 'Abidjan, Côte d\'Ivoire',
            'phone':   '',
            'email':   '',
            'tax_id':  '',
            'rccm':    '',
        }


# ══════════════════════════════════════════════════════════════════════════════
# DOCUMENTS RH — VUES ADMIN/WEB
# ══════════════════════════════════════════════════════════════════════════════

class HRDocumentListView(HRDocumentAccessMixin, View):
    """Liste toutes les demandes de documents — vue admin"""
    def get(self, request):
        qs = HRDocument.objects.select_related('employee', 'reviewed_by')

        status   = request.GET.get('status', '')
        doc_type = request.GET.get('doc_type', '')

        if status:
            qs = qs.filter(status=status)
        if doc_type:
            qs = qs.filter(doc_type=doc_type)

        # Compteurs pour les badges
        counts = {
            'pending':   HRDocument.objects.filter(status='pending').count(),
            'approved':  HRDocument.objects.filter(status='approved').count(),
            'generated': HRDocument.objects.filter(status='generated').count(),
            'rejected':  HRDocument.objects.filter(status='rejected').count(),
        }

        ctx = {
            'documents': qs,
            'counts':    counts,
            'doc_types': HRDocument.DOC_TYPE_CHOICES,
        }
        return render(request, 'web/hr/document_list.html', ctx)



class HRDocumentReviewView(HRDocumentAccessMixin, View):
    """Approuver, refuser ou générer le PDF d'une demande"""

    def get(self, request, pk):
        doc = get_object_or_404(HRDocument.objects.select_related(
            'employee', 'employee__staff_profile',
            'signed_by', 'reviewed_by'), pk=pk)
        ctx = {'doc': doc}
        return render(request, 'web/hr/document_review.html', ctx)

    def post(self, request, pk):
        doc    = get_object_or_404(HRDocument, pk=pk)
        action = request.POST.get('action')

        if action == 'approve':
            doc.status      = HRDocument.APPROVED
            doc.reviewed_by = request.user
            doc.reviewed_at = timezone.now()
            doc.review_note = request.POST.get('note', '')
            doc.save()
            messages.success(request,
                f'Demande {doc.reference} approuvée. Vous pouvez maintenant générer le PDF.')
            return redirect('web:hr-doc-review', pk=pk)

        elif action == 'reject':
            doc.status      = HRDocument.REJECTED
            doc.reviewed_by = request.user
            doc.reviewed_at = timezone.now()
            doc.review_note = request.POST.get('note', '')
            doc.save()
            messages.warning(request, f'Demande {doc.reference} refusée.')
            return redirect('web:hr-doc-list')

        elif action == 'generate':
            return self._generate_pdf(request, doc)

        elif action == 'submit_for_sign':
            if doc.status != HRDocument.GENERATED:
                messages.error(request,
                    'Le PDF doit d\'abord être généré avant de soumettre au DG.')
                return redirect('web:hr-doc-review', pk=pk)
            doc.status = HRDocument.PENDING_SIGN
            doc.save(update_fields=['status', 'updated_at'])
            messages.success(request,
                f'{doc.reference} marqué comme soumis au DG pour signature.')
            return redirect('web:hr-doc-review', pk=pk)

        elif action == 'upload_signed':
            if not request.FILES.get('signed_file'):
                messages.error(request, 'Veuillez sélectionner un fichier.')
                return redirect('web:hr-doc-review', pk=pk)
            if doc.status not in [HRDocument.PENDING_SIGN, HRDocument.GENERATED]:
                messages.error(request,
                    'Le document doit être généré avant de joindre la version signée.')
                return redirect('web:hr-doc-review', pk=pk)
            doc.signed_file = request.FILES['signed_file']
            doc.status      = HRDocument.SIGNED
            doc.signed_by   = request.user
            doc.signed_at   = timezone.now()
            doc.save()
            try:
                from apps.notifications.firebase import notify_document_ready
                notify_document_ready(doc)
            except Exception:
                pass
            messages.success(request,
                f'Document signé joint. '
                f'{doc.employee.full_name} peut maintenant le télécharger.')
            return redirect('web:hr-doc-review', pk=pk)

        return redirect('web:hr-doc-review', pk=pk)

    def _generate_pdf(self, request, doc):
        if not WEASYPRINT_AVAILABLE:
            messages.error(request,
                'WeasyPrint non installé. Exécutez : pip install weasyprint')
            return redirect('web:hr-doc-review', pk=doc.pk)

        if doc.status not in [
            HRDocument.APPROVED, HRDocument.GENERATED,
            HRDocument.PENDING_SIGN, HRDocument.SIGNED,  # ← permettre regénération
        ]:
            messages.error(request, 'Le document doit d\'abord être approuvé.')
            return redirect('web:hr-doc-review', pk=doc.pk)

        template_map = {
            HRDocument.WORK_CERTIFICATE:   'web/hr/pdf/work_certificate.html',
            HRDocument.FIRST_SERVICE_CERT: 'web/hr/pdf/first_service_cert.html',
            HRDocument.ABSENCE_AUTH:       'web/hr/pdf/absence_auth.html',
            HRDocument.WORK_CONTRACT:      'web/hr/pdf/work_contract.html',
        }
        template_name = template_map.get(doc.doc_type)
        if not template_name:
            messages.error(request, 'Type de document inconnu.')
            return redirect('web:hr-doc-review', pk=doc.pk)

        try:
            staff = doc.employee.staff_profile
        except StaffProfile.DoesNotExist:
            staff = None

        ctx = {
            'doc':     doc,
            'staff':   staff,
            'company': _get_company_info(),
            'today':   timezone.now().date(),
        }

        html_string = render_to_string(template_name, ctx)
        html        = HTML(string=html_string, base_url=request.build_absolute_uri('/'))
        pdf_bytes   = html.write_pdf()

        filename  = f"{doc.reference}.pdf"
        file_path = os.path.join(settings.MEDIA_ROOT, 'hr_documents', filename)
        os.makedirs(os.path.dirname(file_path), exist_ok=True)

        with open(file_path, 'wb') as f:
            f.write(pdf_bytes)

        doc.pdf_file     = f"hr_documents/{filename}"
        doc.status       = HRDocument.GENERATED
        doc.generated_at = timezone.now()
        doc.save()

        messages.success(request, f'PDF généré avec succès : {doc.reference}')
        return redirect('web:hr-doc-review', pk=doc.pk)

class HRDocumentDownloadView(LoginRequiredMixin, View):
    """Téléchargement du document RH."""

    def get(self, request, pk):
        doc  = get_object_or_404(HRDocument, pk=pk)
        role = getattr(request.user, 'role', '')
        is_staff = role in ['admin', 'hr', 'secretary']

        # ── Contrôle d'accès ──────────────────────────────────────────────────
        if not is_staff and doc.employee != request.user:
            return render(request, 'web/errors/access_denied.html', status=403)

        # ── Choisir le fichier à télécharger ──────────────────────────────────
        source = request.GET.get('source', '')

        if is_staff and source == 'generated':
            # Staff demande le PDF non signé
            file_field = doc.pdf_file
            suffix     = ''
        elif is_staff:
            # Staff — préférer le signé, fallback sur le généré
            file_field = doc.signed_file or doc.pdf_file
            suffix     = '_signe' if doc.signed_file else ''
        else:
            # Employé — seulement le document signé
            if not doc.is_available:
                messages.error(
                    request,
                    'Document pas encore disponible. '
                    'Il sera téléchargeable une fois signé par le DG.'
                )
                return redirect('web:my-documents')
            file_field = doc.signed_file
            suffix     = '_signe'

        # ── Vérifications fichier ─────────────────────────────────────────────
        if not file_field:
            messages.error(request, 'Aucun fichier disponible.')
            if is_staff:
                return redirect('web:hr-doc-review', pk=pk)
            return redirect('web:my-documents')

        file_path = os.path.join(settings.MEDIA_ROOT, file_field.name)
        if not os.path.exists(file_path):
            messages.error(request, f'Fichier introuvable : {file_field.name}')
            if is_staff:
                return redirect('web:hr-doc-review', pk=pk)
            return redirect('web:my-documents')

        # ── Retourner le fichier ──────────────────────────────────────────────
        response = FileResponse(
            open(file_path, 'rb'),
            content_type='application/pdf'
        )
        response['Content-Disposition'] = (
            f'attachment; filename="{doc.reference}{suffix}.pdf"'
        )
        return response
# ══════════════════════════════════════════════════════════════════════════════
# VUES EMPLOYÉ — Demander un document
# ══════════════════════════════════════════════════════════════════════════════

class MyDocumentsView(LoginRequiredMixin, View):
    """L'employé voit ses demandes et peut en créer une nouvelle"""
    def get(self, request):
        documents = HRDocument.objects.filter(
            employee=request.user
        ).order_by('-created_at')
        ctx = {
            'documents': documents,
            'doc_types': HRDocument.DOC_TYPE_CHOICES,
        }
        return render(request, 'web/hr/my_documents.html', ctx)


class RequestDocumentView(LoginRequiredMixin, View):
    """L'employé soumet une demande de document"""

    def get(self, request):
        doc_type = request.GET.get('type', '')
        ctx = {
            'doc_types':      HRDocument.DOC_TYPE_CHOICES,
            'selected_type':  doc_type,
        }
        return render(request, 'web/hr/request_document.html', ctx)

    def post(self, request):
        doc_type = request.POST.get('doc_type')
        if not doc_type:
            messages.error(request, 'Veuillez sélectionner un type de document.')
            return redirect('web:request-document')

        doc = HRDocument(
            employee = request.user,
            doc_type = doc_type,
            reason   = request.POST.get('reason', ''),
        )

        # Champs spécifiques selon le type
        if doc_type == HRDocument.ABSENCE_AUTH:
            doc.absence_start  = request.POST.get('absence_start') or None
            doc.absence_end    = request.POST.get('absence_end') or None
            doc.absence_reason = request.POST.get('absence_reason', '')

        elif doc_type == HRDocument.WORK_CONTRACT:
            doc.contract_type  = request.POST.get('contract_type', '')
            doc.contract_start = request.POST.get('contract_start') or None
            doc.contract_end   = request.POST.get('contract_end') or None

        doc.save()
        messages.success(request,
            f'Demande {doc.reference} soumise avec succès. '
            f'Vous serez notifié dès qu\'elle sera traitée.')
        return redirect('web:my-documents')







class JournalListView(AccountingAccessMixin, ListView):
    model = Journal
    template_name = "web/accounting/journal_list.html"
    context_object_name = "journals"
    paginate_by = 20

    def get_queryset(self):
        qs = Journal.objects.select_related(
            "default_debit_account",
            "default_credit_account",
        ).order_by("code")

        q = self.request.GET.get("q")
        if q:
            qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q))
        return qs


class AccountListView(AccountingAccessMixin, ListView):
    model = Account
    template_name = "web/accounting/account_list.html"
    context_object_name = "accounts"
    paginate_by = 30

    def get_queryset(self):
        qs = Account.objects.select_related("parent").order_by("number")

        q = self.request.GET.get("q")
        account_type = self.request.GET.get("account_type")
        is_active = self.request.GET.get("is_active")

        if q:
            qs = qs.filter(Q(number__icontains=q) | Q(name__icontains=q))
        if account_type:
            qs = qs.filter(account_type=account_type)
        if is_active in ["true", "false"]:
            qs = qs.filter(is_active=(is_active == "true"))

        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["account_types"] = Account.TYPE_CHOICES
        return ctx


class ThirdPartyListView(AccountingAccessMixin, ListView):
    model = ThirdParty
    template_name = "web/accounting/third_party_list.html"
    context_object_name = "third_parties"
    paginate_by = 25

    def get_queryset(self):
        qs = ThirdParty.objects.select_related("linked_user").order_by("name")

        q = self.request.GET.get("q")
        third_party_type = self.request.GET.get("third_party_type")

        if q:
            qs = qs.filter(
                Q(code__icontains=q) |
                Q(name__icontains=q) |
                Q(phone__icontains=q) |
                Q(email__icontains=q)
            )
        if third_party_type:
            qs = qs.filter(third_party_type=third_party_type)

        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["third_party_types"] = ThirdParty.TYPE_CHOICES
        return ctx


class AccountingEntryListView(AccountingAccessMixin, ListView):
    model = AccountingEntry
    template_name = "web/accounting/entry_list.html"
    context_object_name = "entries"
    paginate_by = 20

    def get_queryset(self):
        qs = (
            AccountingEntry.objects
            .select_related("journal", "period", "created_by", "validated_by")
            .prefetch_related("lines")
            .order_by("-entry_date", "-created_at")
        )

        q = self.request.GET.get("q")
        status = self.request.GET.get("status")
        journal = self.request.GET.get("journal")
        period = self.request.GET.get("period")

        if q:
            qs = qs.filter(
                Q(entry_number__icontains=q) |
                Q(reference__icontains=q) |
                Q(description__icontains=q)
            )
        if status:
            qs = qs.filter(status=status)
        if journal:
            qs = qs.filter(journal_id=journal)
        if period:
            qs = qs.filter(period_id=period)

        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["journals"] = Journal.objects.filter(is_active=True).order_by("code")
        ctx["periods"] = AccountingPeriod.objects.filter(is_active=True).order_by("-start_date")
        return ctx


class AccountingEntryCreateView(AccountingAccessMixin, View):
    template_name = "web/accounting/entry_form.html"

    def get(self, request):
        form = AccountingEntryForm()
        formset = AccountingEntryLineFormSet()
        return render(request, self.template_name, {
            "form": form,
            "formset": formset,
            "page_mode": "create",
        })

    def post(self, request):
        form = AccountingEntryForm(request.POST)
        formset = AccountingEntryLineFormSet(request.POST)

        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                entry = form.save(commit=False)
                entry.created_by = request.user
                entry.status = AccountingEntry.DRAFT
                entry.save()

                formset.instance = entry
                formset.save()

            messages.success(request, "Écriture comptable enregistrée avec succès.")
            return redirect("web:accounting-entry-list")

        messages.error(request, "Veuillez corriger les erreurs du formulaire.")
        return render(request, self.template_name, {
            "form": form,
            "formset": formset,
            "page_mode": "create",
        })


class AccountingBalanceView(AccountingAccessMixin, TemplateView):
    template_name = "web/accounting/balance.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)

        period_id = self.request.GET.get("period")
        date_from = self.request.GET.get("date_from")
        date_to = self.request.GET.get("date_to")

        report = build_balance_report(
            period_id=period_id or None,
            date_from=date_from or None,
            date_to=date_to or None,
        )

        ctx["report"] = report
        ctx["periods"] = AccountingPeriod.objects.filter(is_active=True).order_by("-start_date")
        ctx["period_selected"] = period_id or ""
        ctx["date_from"] = date_from or ""
        ctx["date_to"] = date_to or ""
        return ctx



# apps/web/views.py — Remplacer les deux AccountingDashboardView par celle-ci

class AccountingDashboardView(AccountingAccessMixin, TemplateView):
    template_name = "web/accounting/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)

        today       = timezone.now().date()
        month_start = today.replace(day=1)
        year_start  = today.replace(month=1, day=1)

        # ── Revenus (factures payées) ──────────────────────────────────────
        revenue_month = Invoice.objects.filter(
            status='paid',
            paid_at__gte=month_start
        ).aggregate(total=Sum('items__unit_price'))['total'] or 0

        revenue_year = Invoice.objects.filter(
            status='paid',
            paid_at__year=today.year
        ).aggregate(total=Sum('items__unit_price'))['total'] or 0

        # ── Dépenses ──────────────────────────────────────────────────────
        expenses_month = Expense.objects.filter(
            expense_date__gte=month_start,
            status__in=['validated', 'paid']
        ).aggregate(total=Sum('amount'))['total'] or 0

        expenses_year = Expense.objects.filter(
            expense_date__year=today.year,
            status__in=['validated', 'paid']
        ).aggregate(total=Sum('amount'))['total'] or 0

        # ── Solde ─────────────────────────────────────────────────────────
        balance_month = float(revenue_month) - float(expenses_month)
        balance_year  = float(revenue_year)  - float(expenses_year)

        # ── Factures en attente ───────────────────────────────────────────
        pending_invoices = Invoice.objects.filter(status='pending')
        pending_amount   = pending_invoices.aggregate(
            total=Sum('items__unit_price')
        )['total'] or 0

        # ── Dépenses par catégorie ce mois ────────────────────────────────
        expenses_by_category = Expense.objects.filter(
            expense_date__gte=month_start,
            status__in=['validated', 'paid']
        ).values(
            'category__name', 'category__color', 'category__icon'
        ).annotate(total=Sum('amount')).order_by('-total')

        # ── Revenus 6 derniers mois ───────────────────────────────────────
        monthly_data = []
        MONTHS_FR = ['Jan','Fév','Mar','Avr','Mai','Jun',
                     'Jul','Aoû','Sep','Oct','Nov','Déc']
        for i in range(5, -1, -1):
            d       = today.replace(day=1) - timedelta(days=i * 30)
            m_start = d.replace(day=1)
            m_end   = d.replace(day=calendar.monthrange(d.year, d.month)[1])
            rev = Invoice.objects.filter(
                status='paid',
                paid_at__date__gte=m_start,
                paid_at__date__lte=m_end
            ).aggregate(t=Sum('items__unit_price'))['t'] or 0
            exp = Expense.objects.filter(
                expense_date__gte=m_start,
                expense_date__lte=m_end,
                status__in=['validated', 'paid']
            ).aggregate(t=Sum('amount'))['t'] or 0
            monthly_data.append({
                'label':    MONTHS_FR[d.month - 1],
                'revenue':  float(rev),
                'expenses': float(exp),
                'balance':  float(rev) - float(exp),
            })

        # ── Comptabilité (journaux, comptes, écritures) ───────────────────
        ctx.update({
            # Revenus / dépenses
            'revenue_month':          revenue_month,
            'revenue_year':           revenue_year,
            'expenses_month':         expenses_month,
            'expenses_year':          expenses_year,
            'balance_month':          balance_month,
            'balance_year':           balance_year,
            'pending_invoices_count': pending_invoices.count(),
            'pending_amount':         pending_amount,
            'expenses_by_category':   expenses_by_category,
            'monthly_data':           monthly_data,
            'today':                  today,

            # Comptabilité OHADA
            'journals_count':         Journal.objects.filter(is_active=True).count(),
            'accounts_count':         Account.objects.filter(is_active=True).count(),
            'third_parties_count':    ThirdParty.objects.filter(is_active=True).count(),
            'entries_count':          AccountingEntry.objects.count(),
            'draft_entries_count':    AccountingEntry.objects.filter(
                                          status=AccountingEntry.DRAFT
                                      ).count(),
            'posted_entries_count':   AccountingEntry.objects.filter(
                                          status=AccountingEntry.POSTED
                                      ).count(),
            'recent_entries':         AccountingEntry.objects.select_related(
                                          'journal', 'period'
                                      ).order_by('-entry_date', '-created_at')[:8],
            'recent_expenses':        Expense.objects.select_related(
                                          'category', 'created_by'
                                      ).order_by('-created_at')[:8],
        })

        return ctx


class AccountingGeneralLedgerView(AccountingAccessMixin, TemplateView):
    template_name = "web/accounting/general_ledger.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)

        period_id = self.request.GET.get("period")
        account_id = self.request.GET.get("account")
        date_from = self.request.GET.get("date_from")
        date_to = self.request.GET.get("date_to")

        report = build_general_ledger(
            period_id=period_id or None,
            date_from=date_from or None,
            date_to=date_to or None,
            account_id=account_id or None,
        )

        ctx["report"] = report
        ctx["periods"] = AccountingPeriod.objects.filter(is_active=True).order_by("-start_date")
        ctx["accounts"] = Account.objects.filter(is_active=True).order_by("number")
        ctx["period_selected"] = period_id or ""
        ctx["account_selected"] = account_id or ""
        ctx["date_from"] = date_from or ""
        ctx["date_to"] = date_to or ""
        return ctx


class AccountingThirdPartyBalanceView(AccountingAccessMixin, TemplateView):
    template_name = "web/accounting/third_party_balance.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)

        period_id = self.request.GET.get("period")
        third_party_id = self.request.GET.get("third_party")
        date_from = self.request.GET.get("date_from")
        date_to = self.request.GET.get("date_to")

        report = build_third_party_balance(
            period_id=period_id or None,
            date_from=date_from or None,
            date_to=date_to or None,
            third_party_id=third_party_id or None,
        )

        ctx["report"] = report
        ctx["periods"] = AccountingPeriod.objects.filter(is_active=True).order_by("-start_date")
        ctx["third_parties"] = ThirdParty.objects.filter(is_active=True).order_by("name")
        ctx["period_selected"] = period_id or ""
        ctx["third_party_selected"] = third_party_id or ""
        ctx["date_from"] = date_from or ""
        ctx["date_to"] = date_to or ""
        return ctx


class AccountingThirdPartyLedgerView(AccountingAccessMixin, TemplateView):
    template_name = "web/accounting/third_party_ledger.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)

        period_id = self.request.GET.get("period")
        third_party_id = self.request.GET.get("third_party")
        date_from = self.request.GET.get("date_from")
        date_to = self.request.GET.get("date_to")

        report = build_third_party_ledger(
            period_id=period_id or None,
            date_from=date_from or None,
            date_to=date_to or None,
            third_party_id=third_party_id or None,
        )

        ctx["report"] = report
        ctx["periods"] = AccountingPeriod.objects.filter(is_active=True).order_by("-start_date")
        ctx["third_parties"] = ThirdParty.objects.filter(is_active=True).order_by("name")
        ctx["period_selected"] = period_id or ""
        ctx["third_party_selected"] = third_party_id or ""
        ctx["date_from"] = date_from or ""
        ctx["date_to"] = date_to or ""
        return ctx
    


class PayrollProfileListView(AccountingAccessMixin, ListView):
    model = PayrollProfile
    template_name = "web/accounting/payroll_profile_list.html"
    context_object_name = "profiles"

    def get_queryset(self):
        qs = PayrollProfile.objects.select_related(
            "employee",
            "account_salary_expense",
            "account_salary_payable",
        ).order_by("employee__first_name", "employee__last_name")

        q = self.request.GET.get("q")
        is_active = self.request.GET.get("is_active")

        if q:
            qs = qs.filter(
                Q(employee__first_name__icontains=q) |
                Q(employee__last_name__icontains=q) |
                Q(employee__email__icontains=q) |
                Q(employee__phone__icontains=q) |
                Q(employee_code__icontains=q) |
                Q(job_title__icontains=q)
            )

        if is_active in ["true", "false"]:
            qs = qs.filter(is_active=(is_active == "true"))

    
        return qs



class PayrollComponentListView(AccountingAccessMixin, ListView):
    model = PayrollComponent
    template_name = "web/accounting/payroll_component_list.html"
    context_object_name = "components"

    def get_queryset(self):
        qs = PayrollComponent.objects.select_related(
            "account",
            "journal",
        ).order_by("component_type", "name")

        q = self.request.GET.get("q")
        component_type = self.request.GET.get("component_type")
        is_active = self.request.GET.get("is_active")

        if q:
            qs = qs.filter(
                Q(code__icontains=q) |
                Q(name__icontains=q) |
                Q(label__icontains=q)
            )

        if component_type:
            qs = qs.filter(component_type=component_type)

        if is_active in ["true", "false"]:
            qs = qs.filter(is_active=(is_active == "true"))

        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["component_types"] = PayrollComponent.COMPONENT_TYPE_CHOICES
        return ctx
    

class PayrollRunListView(AccountingAccessMixin, ListView):
    model = PayrollRun
    template_name = "web/accounting/payroll_run_list.html"
    context_object_name = "runs"

    def get_queryset(self):
        qs = (
            PayrollRun.objects
            .select_related("period", "journal", "created_by", "validated_by")
            .prefetch_related("payslips")
            .order_by("-year", "-month", "-created_at")
        )

        q = self.request.GET.get("q")
        status = self.request.GET.get("status")
        month = self.request.GET.get("month")
        year = self.request.GET.get("year")

        if q:
            qs = qs.filter(
                Q(code__icontains=q) |
                Q(description__icontains=q)
            )

        if status:
            qs = qs.filter(status=status)

        if month:
            qs = qs.filter(month=month)

        if year:
            qs = qs.filter(year=year)

        return qs





class PayslipListView(AccountingAccessMixin, ListView):
    model = Payslip
    template_name = "web/accounting/payslip_list.html"
    context_object_name = "payslips"

    def get_queryset(self):
        qs = Payslip.objects.select_related(
            "employee",
            "payroll_run"
        ).order_by("-created_at")

        run = self.request.GET.get("run")
        q = self.request.GET.get("q")

        if run:
            qs = qs.filter(payroll_run_id=run)

        if q:
            qs = qs.filter(
                Q(reference__icontains=q) |
                Q(employee__first_name__icontains=q) |
                Q(employee__last_name__icontains=q) |
                Q(employee__email__icontains=q) |
                Q(employee__phone__icontains=q)
            )

        return qs


class PayslipDetailView(AccountingAccessMixin, DetailView):
    model = Payslip
    template_name = "web/accounting/payslip_detail.html"
    context_object_name = "payslip"

    def get_queryset(self):
        return (
            Payslip.objects
            .select_related(
                "employee",
                "payroll_run",
                "payroll_profile",
                "third_party",
                "accounting_entry",
            )
            .prefetch_related("lines")
        )



class PayslipPDFView(AccountingAccessMixin, View):
    def get(self, request, pk):
        payslip = (
            Payslip.objects
            .select_related(
                "employee",
                "payroll_run",
                "payroll_profile",
                "third_party",
                "accounting_entry",
            )
            .prefetch_related("lines")
            .get(pk=pk)
        )

        html_string = render_to_string(
            "web/accounting/payslip_pdf.html",
            {"payslip": payslip}
        )

        pdf = HTML(string=html_string).write_pdf()

        response = HttpResponse(pdf, content_type="application/pdf")
        response["Content-Disposition"] = f'filename="bulletin_{payslip.reference}.pdf"'
        return response
    


from apps.accounting.payroll_accounting_service import generate_payroll_accounting_entry

class PayrollRunPostView(AccountingAccessMixin, View):
    def post(self, request, pk):
        run = get_object_or_404(PayrollRun, pk=pk)

        try:
            generate_payroll_accounting_entry(run, user=request.user)
            messages.success(request, "Paie comptabilisée avec succès.")
        except Exception as e:
            messages.error(request, str(e))

        return redirect("web:payroll-run-list")
    


from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.views import View

from apps.hr.models import StaffProfile
from apps.accounting.models import PayrollRun, PayrollRunEmployee, PayrollProfile
from apps.accounting.forms import PayrollRunEmployeeSelectionFormSet




class PayrollRunPrepareView(AccountingAccessMixin, View):
    template_name = "web/accounting/payroll_run_prepare.html"

    def _sync_payroll_profiles_from_hr(self, payroll_run):
        staff_members = (
            StaffProfile.objects
            .select_related("user")
            .filter(status=StaffProfile.ACTIVE)
            .order_by("user__last_name", "user__first_name")
        )

        already_processed_employee_ids = set()

        if getattr(payroll_run, "run_type", None) == PayrollRun.SUPPLEMENTARY:
            already_processed_employee_ids = set(
                Payslip.objects.filter(
                    payroll_run__month=payroll_run.month,
                    payroll_run__year=payroll_run.year,
                )
                .exclude(payroll_run=payroll_run)
                .values_list("employee_id", flat=True)
            )

        for staff in staff_members:
            if staff.user_id in already_processed_employee_ids:
                continue

            payroll_profile, _ = PayrollProfile.objects.get_or_create(
                employee=staff.user,
                defaults={
                    "employee_code": staff.employee_id or "",
                    "job_title": staff.job_title or "",
                    "salary_base": staff.base_salary or 0,
                    "is_active": True,
                }
            )

            changed = False

            if payroll_profile.employee_code != (staff.employee_id or ""):
                payroll_profile.employee_code = staff.employee_id or ""
                changed = True

            if payroll_profile.job_title != (staff.job_title or ""):
                payroll_profile.job_title = staff.job_title or ""
                changed = True

            if payroll_profile.salary_base != (staff.base_salary or 0):
                payroll_profile.salary_base = staff.base_salary or 0
                changed = True

            if not payroll_profile.is_active:
                payroll_profile.is_active = True
                changed = True

            if changed:
                payroll_profile.save()

            PayrollRunEmployee.objects.get_or_create(
                payroll_run=payroll_run,
                employee=staff.user,
                defaults={
                    "payroll_profile": payroll_profile,
                    "is_selected": False,
                    "approved_by_dg": False,
                    "status": PayrollRunEmployee.PENDING,
                }
            )

    def get(self, request, pk):
        payroll_run = get_object_or_404(PayrollRun, pk=pk)

        self._sync_payroll_profiles_from_hr(payroll_run)

        queryset = (
            payroll_run.selected_employees
            .select_related("employee", "payroll_profile")
            .order_by("employee__last_name", "employee__first_name")
        )

        formset = PayrollRunEmployeeSelectionFormSet(queryset=queryset)

        return render(request, self.template_name, {
            "payroll_run": payroll_run,
            "formset": formset,
        })

    def post(self, request, pk):
        payroll_run = get_object_or_404(PayrollRun, pk=pk)

        self._sync_payroll_profiles_from_hr(payroll_run)

        queryset = (
            payroll_run.selected_employees
            .select_related("employee", "payroll_profile")
            .order_by("employee__last_name", "employee__first_name")
        )

        formset = PayrollRunEmployeeSelectionFormSet(request.POST, queryset=queryset)

        if formset.is_valid():
            instances = formset.save(commit=False)

            for obj in instances:
                obj.prepared_by = request.user
                obj.status = (
                    PayrollRunEmployee.APPROVED
                    if obj.is_selected and obj.approved_by_dg
                    else PayrollRunEmployee.PENDING
                )
                obj.save()

            messages.success(request, "Sélection des employés enregistrée.")
            return redirect("web:payroll-run-list")

        messages.error(request, "Veuillez corriger les erreurs.")
        return render(request, self.template_name, {
            "payroll_run": payroll_run,
            "formset": formset,
        })



from django.views import View
from django.shortcuts import redirect, get_object_or_404
from django.contrib import messages
from django.db import transaction

from apps.accounting.models import PayrollRun, PayrollRunEmployee
from apps.accounting.payroll_services import generate_payslip_for_employee


class PayrollRunGenerateView(AccountingAccessMixin, View):

    def post(self, request, pk):
        payroll_run = get_object_or_404(PayrollRun, pk=pk)

        if payroll_run.status == PayrollRun.CALCULATED:
            messages.warning(request, "Cette paie a déjà été générée.")
            return redirect("web:payroll-run-list")

        selected_items = (
            payroll_run.selected_employees
            .select_related("employee", "payroll_profile")
            .filter(is_selected=True, approved_by_dg=True)
        )

        if not selected_items.exists():
            messages.error(request, "Aucun employé validé par le DG.")
            return redirect("web:payroll-run-list")

        generated_count = 0
        skipped_count   = 0
        errors          = []

        for item in selected_items:
            try:
                with transaction.atomic():
                    generate_payslip_for_employee(
                        payroll_run=payroll_run,
                        employee=item.employee
                    )
                    item.status      = PayrollRunEmployee.GENERATED
                    item.launched_by = request.user
                    item.save(update_fields=["status", "launched_by", "updated_at"])
                    generated_count += 1

            except ValidationError as e:
                skipped_count += 1
                errors.append(
                    f"{item.employee.full_name} : "
                    f"{', '.join(e.messages)}"
                )

            except Exception as e:
                skipped_count += 1
                errors.append(f"{item.employee.full_name} : {e}")

        if generated_count > 0:
            payroll_run.status = PayrollRun.CALCULATED
            payroll_run.save(update_fields=["status", "updated_at"])
            messages.success(
                request,
                f"Paie générée pour {generated_count} employé(s)."
            )

        for err in errors:
            messages.warning(request, err)

        if generated_count == 0 and skipped_count > 0:
            messages.warning(
                request,
                "Aucun nouveau bulletin généré — tous existent déjà pour cette période."
            )

        return redirect("web:payroll-run-list")


class PayrollRunCreateView(AccountingAccessMixin, CreateView):
    model = PayrollRun
    form_class = PayrollRunForm
    template_name = "web/accounting/payroll_run_form.html"
    success_url = reverse_lazy("web:payroll-run-list")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["period"].queryset = AccountingPeriod.objects.filter(is_active=True).order_by("-start_date")
        form.fields["journal"].queryset = Journal.objects.filter(
            is_active=True,
            journal_type=Journal.PAYROLL
        ).order_by("code")
        return form

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        messages.success(self.request, "Lancement de paie créé avec succès.")
        return super().form_valid(form)
    



class PayrollRunCreateSupplementaryView(AccountingAccessMixin, View):
    def post(self, request, pk):
        parent_run = get_object_or_404(PayrollRun, pk=pk)

        supplementary_run = PayrollRun.objects.create(
            period=parent_run.period,
            month=parent_run.month,
            year=parent_run.year,
            journal=parent_run.journal,
            run_type=PayrollRun.SUPPLEMENTARY,
            parent_run=parent_run,
            description=f"Complément paie {parent_run.month:02d}/{parent_run.year}",
            created_by=request.user,
        )

        messages.success(request, "Paie complémentaire créée avec succès.")
        return redirect("web:payroll-run-prepare", pk=supplementary_run.pk)



class AccountingIncomeStatementView(AccountingAccessMixin, TemplateView):
    template_name = "web/accounting/income_statement.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)

        period_id = self.request.GET.get("period")
        fiscal_year_id = self.request.GET.get("fiscal_year")

        period = None
        fiscal_year = None

        if period_id:
            period = AccountingPeriod.objects.filter(pk=period_id).first()

        elif fiscal_year_id:
            fiscal_year = FiscalYear.objects.filter(pk=fiscal_year_id).first()

        else:
            period = AccountingPeriod.objects.filter(
                is_active=True
            ).order_by("-start_date").first()

        ctx["periods"] = AccountingPeriod.objects.order_by("-start_date")
        ctx["fiscal_years"] = FiscalYear.objects.order_by("-start_date")
        ctx["selected_period"] = period
        ctx["selected_fiscal_year"] = fiscal_year
        ctx["statement"] = build_income_statement(period=period, fiscal_year=fiscal_year)
        return ctx


class AccountingBalanceSheetView(AccountingAccessMixin, TemplateView):
    template_name = "web/accounting/balance_sheet.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)

        period_id = self.request.GET.get("period")
        fiscal_year_id = self.request.GET.get("fiscal_year")

        period = None
        fiscal_year = None

        if period_id:
            period = AccountingPeriod.objects.filter(pk=period_id).first()

        elif fiscal_year_id:
            fiscal_year = FiscalYear.objects.filter(pk=fiscal_year_id).first()

        else:
            period = AccountingPeriod.objects.filter(
                is_active=True
            ).order_by("-start_date").first()

        ctx["periods"] = AccountingPeriod.objects.order_by("-start_date")
        ctx["fiscal_years"] = FiscalYear.objects.order_by("-start_date")
        ctx["selected_period"] = period
        ctx["selected_fiscal_year"] = fiscal_year
        ctx["statement"] = build_balance_sheet(period=period, fiscal_year=fiscal_year)
        return ctx
    
class AccountingFinancialDashboardView(AccountingAccessMixin, TemplateView):
    template_name = "web/accounting/financial_dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)

        period_id = self.request.GET.get("period")
        fiscal_year_id = self.request.GET.get("fiscal_year")

        period = None
        fiscal_year = None

        if period_id:
            period = AccountingPeriod.objects.filter(pk=period_id).first()
        elif fiscal_year_id:
            fiscal_year = FiscalYear.objects.filter(pk=fiscal_year_id).first()
        else:
            period = AccountingPeriod.objects.filter(
                is_active=True
            ).order_by("-start_date").first()

        ctx["periods"] = AccountingPeriod.objects.order_by("-start_date")
        ctx["fiscal_years"] = FiscalYear.objects.order_by("-start_date")
        ctx["selected_period"] = period
        ctx["selected_fiscal_year"] = fiscal_year
        ctx["dashboard"] = build_financial_dashboard(period=period, fiscal_year=fiscal_year)
        return ctx




# from django.shortcuts import render, redirect, get_object_or_404
# from django.contrib.auth.mixins import LoginRequiredMixin
# from django.contrib import messages
# from django.views import View
# from django.utils import timezone


class PurchaseOrderListView(AccountingAccessMixin, View):
    def get(self, request):
        from apps.accounting.models import PurchaseOrder
        from django.db.models import Q, Sum

        qs = PurchaseOrder.objects.select_related('supplier', 'created_by')

        status = request.GET.get('status', '')
        q      = request.GET.get('q', '')
        if status:
            qs = qs.filter(status=status)
        if q:
            qs = qs.filter(
                Q(reference__icontains=q) |
                Q(supplier__name__icontains=q) |
                Q(object_description__icontains=q)
            )

        # Compteurs par statut
        counts = {s: PurchaseOrder.objects.filter(status=s).count()
                  for s, _ in PurchaseOrder.STATUS_CHOICES}

        ctx = {
            'orders':  qs,
            'counts':  counts,
            'statuses': PurchaseOrder.STATUS_CHOICES,
        }
        return render(request, 'web/accounting/purchase_order_list.html', ctx)


class PurchaseOrderCreateView(AccountingAccessMixin, View):
    def get(self, request):
        from apps.accounting.models import ThirdParty, Account
        from datetime import date
        ctx = {
            'suppliers': ThirdParty.objects.filter(
                third_party_type='supplier', is_active=True
            ).order_by('name'),
            'accounts': Account.objects.filter(
                number__startswith='6', is_active=True
            ).order_by('number'),
            'today': date.today().isoformat(),
        }
        return render(request, 'web/accounting/purchase_order_form.html', ctx)

    def post(self, request):
        from apps.accounting.models import ThirdParty, Account
        from apps.accounting.models import PurchaseOrder, PurchaseOrderLine
        from datetime import date

        try:
            po = PurchaseOrder(
                supplier_id      = request.POST['supplier'],
                order_date       = request.POST['order_date'],
                expected_date    = request.POST.get('expected_date') or None,
                object_description = request.POST.get('object_description', ''),
                payment_method   = request.POST.get('payment_method', 'bank_transfer'),
                payment_terms    = request.POST.get('payment_terms', ''),
                tax_rate         = request.POST.get('tax_rate', 18),
                discount         = request.POST.get('discount', 0) or 0,
                notes            = request.POST.get('notes', ''),
                internal_notes   = request.POST.get('internal_notes', ''),
                created_by       = request.user,
            )
            po.save()

            # Lignes
            descriptions = request.POST.getlist('description[]')
            quantities   = request.POST.getlist('quantity[]')
            unit_prices  = request.POST.getlist('unit_price[]')
            units        = request.POST.getlist('unit[]')
            references   = request.POST.getlist('item_reference[]')
            account_ids  = request.POST.getlist('account_id[]')

            for i, (desc, qty, price) in enumerate(
                zip(descriptions, quantities, unit_prices)
            ):
                if desc and price:
                    line = PurchaseOrderLine(
                        purchase_order = po,
                        description    = desc,
                        quantity       = float(qty) if qty else 1,
                        unit_price     = float(price),
                        unit           = units[i] if i < len(units) else 'unité',
                        reference      = references[i] if i < len(references) else '',
                        order          = i,
                    )
                    if i < len(account_ids) and account_ids[i]:
                        line.account_id = account_ids[i]
                    line.save()

            messages.success(request, f'Bon de commande {po.reference} créé.')
            return redirect('web:purchase-order-detail', pk=po.pk)

        except Exception as e:
            from apps.accounting.models import ThirdParty, Account
            ctx = {
                'error': str(e),
                'suppliers': ThirdParty.objects.filter(
                    third_party_type='supplier', is_active=True
                ).order_by('name'),
                'accounts': Account.objects.filter(
                    number__startswith='6', is_active=True
                ).order_by('number'),
                'data': request.POST,
            }
            return render(request, 'web/accounting/purchase_order_form.html', ctx)


class PurchaseOrderDetailView(AccountingAccessMixin, View):
    def get(self, request, pk):
        from apps.accounting.models import PurchaseOrder
        po = get_object_or_404(
            PurchaseOrder.objects.select_related(
                'supplier', 'created_by', 'approved_by', 'received_by',
                'accounting_entry_reception', 'accounting_entry_payment'
            ).prefetch_related('lines__account'),
            pk=pk
        )
        return render(request, 'web/accounting/purchase_order_detail.html', {'po': po})

    def post(self, request, pk):
        from apps.accounting.models import PurchaseOrder
        from apps.accounting.purchase_order_accounting_service import (
            generate_reception_entry, generate_payment_entry
        )

        po     = get_object_or_404(PurchaseOrder, pk=pk)
        action = request.POST.get('action')

        # ── Workflow transitions ───────────────────────────────────────────────
        if action == 'approve' and po.status == PurchaseOrder.DRAFT:
            po.status      = PurchaseOrder.APPROVED
            po.approved_by = request.user
            po.approved_at = timezone.now()
            po.save()
            messages.success(request, f'{po.reference} approuvé.')

        elif action == 'order' and po.status == PurchaseOrder.APPROVED:
            po.status = PurchaseOrder.ORDERED
            po.save()
            messages.success(request, f'{po.reference} marqué comme commandé.')

        elif action == 'receive' and po.status == PurchaseOrder.ORDERED:
            po.status      = PurchaseOrder.RECEIVED
            po.received_by = request.user
            po.received_at = timezone.now()
            if request.POST.get('delivery_date'):
                po.delivery_date = request.POST['delivery_date']
            po.save()

            # ── Écriture 1 : réception ────────────────────────────────────────
            try:
                entry = generate_reception_entry(po, user=request.user)
                messages.success(
                    request,
                    f'{po.reference} réceptionné. '
                    f'Écriture comptable : {entry.entry_number}'
                )
            except Exception as e:
                messages.warning(
                    request,
                    f'{po.reference} réceptionné. '
                    f'⚠ Comptabilisation auto échouée : {e}'
                )

        elif action == 'invoice' and po.status == PurchaseOrder.RECEIVED:
            po.status = PurchaseOrder.INVOICED
            if request.POST.get('supplier_invoice_ref'):
                po.notes = f"Facture fournisseur : {request.POST['supplier_invoice_ref']}\n" + po.notes
            po.save()
            messages.success(request, f'{po.reference} marqué comme facturé.')

        elif action == 'pay' and po.status in [PurchaseOrder.INVOICED, PurchaseOrder.RECEIVED]:
            po.status         = PurchaseOrder.PAID
            po.paid_at        = timezone.now()
            po.payment_method = request.POST.get('payment_method', po.payment_method)
            po.save()

            # ── Écriture 2 : paiement ─────────────────────────────────────────
            try:
                entry = generate_payment_entry(po, user=request.user)
                messages.success(
                    request,
                    f'{po.reference} payé. '
                    f'Écriture comptable : {entry.entry_number}'
                )
            except Exception as e:
                messages.warning(
                    request,
                    f'{po.reference} payé. '
                    f'⚠ Comptabilisation auto échouée : {e}'
                )

        elif action == 'cancel':
            po.status = PurchaseOrder.CANCELLED
            po.save()
            messages.warning(request, f'{po.reference} annulé.')

        elif action == 'post_reception':
            # Comptabiliser réception manuellement
            try:
                entry = generate_reception_entry(po, user=request.user)
                messages.success(request, f'Écriture réception : {entry.entry_number}')
            except Exception as e:
                messages.error(request, f'Erreur : {e}')

        elif action == 'post_payment':
            # Comptabiliser paiement manuellement
            try:
                entry = generate_payment_entry(po, user=request.user)
                messages.success(request, f'Écriture paiement : {entry.entry_number}')
            except Exception as e:
                messages.error(request, f'Erreur : {e}')

        return redirect('web:purchase-order-detail', pk=pk)









class AnalyticsDashboardView(AdminOnlyMixin, View):
    """
    Dashboard des visites — admin uniquement.
    URL : /dashboard/analytics/
    """

    def get(self, request):
        from datetime import date, timedelta
        from django.db.models import Count, Q
        from django.db.models.functions import TruncDate, TruncMonth, TruncYear
        from apps.analytics.models import PageVisit

        today      = date.today()
        month_start = today.replace(day=1)
        year_start  = today.replace(month=1, day=1)

        # ── Filtres ────────────────────────────────────────────────────────────
        period    = request.GET.get('period', '30')   # 7, 30, 90, 365
        page_type = request.GET.get('type', 'all')    # all, vitrine, platform

        try:
            days = int(period)
        except ValueError:
            days = 30

        date_from = today - timedelta(days=days)

        qs = PageVisit.objects.filter(visited_at__date__gte=date_from)
        if page_type != 'all':
            qs = qs.filter(page_type=page_type)

        # ── Totaux ────────────────────────────────────────────────────────────
        total_visits   = qs.count()
        vitrine_visits = qs.filter(page_type=PageVisit.VITRINE).count()
        platform_visits = qs.filter(page_type=PageVisit.PLATFORM).count()
        unique_ips     = qs.values('ip_address').distinct().count()

        # ── Aujourd'hui ───────────────────────────────────────────────────────
        today_visits = PageVisit.objects.filter(
            visited_at__date=today
        ).count()

        # ── Ce mois ───────────────────────────────────────────────────────────
        month_visits = PageVisit.objects.filter(
            visited_at__date__gte=month_start
        ).count()

        # ── Cette année ───────────────────────────────────────────────────────
        year_visits = PageVisit.objects.filter(
            visited_at__date__gte=year_start
        ).count()

        # ── Visites par jour ─────────────────────────────────────────────────
        daily_data = list(
            qs.annotate(day=TruncDate('visited_at'))
            .values('day')
            .annotate(
                total=Count('id'),
                vitrine=Count('id', filter=Q(page_type=PageVisit.VITRINE)),
                platform=Count('id', filter=Q(page_type=PageVisit.PLATFORM)),
            )
            .order_by('day')
        )

        # ── Visites par mois (12 derniers mois) ───────────────────────────────
        monthly_data = list(
            PageVisit.objects.filter(
                visited_at__date__gte=today - timedelta(days=365)
            ).annotate(month=TruncMonth('visited_at'))
            .values('month')
            .annotate(
                total=Count('id'),
                vitrine=Count('id', filter=Q(page_type=PageVisit.VITRINE)),
                platform=Count('id', filter=Q(page_type=PageVisit.PLATFORM)),
            )
            .order_by('month')
        )

        # ── Par pays (top 15) ─────────────────────────────────────────────────
        countries = list(
            qs.filter(country_code__gt='')
            .values('country_code', 'country_name')
            .annotate(total=Count('id'))
            .order_by('-total')[:15]
        )

        # ── Pages les plus visitées ───────────────────────────────────────────
        top_pages = list(
            qs.values('path')
            .annotate(total=Count('id'))
            .order_by('-total')[:10]
        )

        # ── Utilisateurs connectés vs anonymes ────────────────────────────────
        auth_visits  = qs.filter(user__isnull=False).count()
        anon_visits  = qs.filter(user__isnull=True).count()

        # ── Dernières visites ─────────────────────────────────────────────────
        recent_visits = PageVisit.objects.select_related('user').order_by(
            '-visited_at'
        )[:20]

        import json

        ctx = {
            'today':           today,
            'period':          period,
            'page_type':       page_type,
            # Totaux
            'total_visits':    total_visits,
            'vitrine_visits':  vitrine_visits,
            'platform_visits': platform_visits,
            'unique_ips':      unique_ips,
            'today_visits':    today_visits,
            'month_visits':    month_visits,
            'year_visits':     year_visits,
            'auth_visits':     auth_visits,
            'anon_visits':     anon_visits,
            # Graphiques
            'daily_data_json':   json.dumps([
                {
                    'day':      d['day'].strftime('%d/%m'),
                    'total':    d['total'],
                    'vitrine':  d['vitrine'],
                    'platform': d['platform'],
                }
                for d in daily_data
            ]),
            'monthly_data_json': json.dumps([
                {
                    'month':    m['month'].strftime('%b %Y'),
                    'total':    m['total'],
                    'vitrine':  m['vitrine'],
                    'platform': m['platform'],
                }
                for m in monthly_data
            ]),
            # Listes
            'countries':     countries,
            'top_pages':     top_pages,
            'recent_visits': recent_visits,
        }
        return render(request, 'web/analytics/dashboard.html', ctx)




class VitrineConfigView(AdminOnlyMixin, View):
    template_name = 'web/config/vitrine_config.html'

    def get(self, request):
        from apps.config.models import VitrineConfig, VitrineProduct, VitrineNews
        config   = VitrineConfig.get_config()
        products = VitrineProduct.objects.all()
        news     = VitrineNews.objects.all()
        return render(request, self.template_name, {
            'config':   config,
            'products': products,
            'news':     news,
        })

    def post(self, request):
        from apps.config.models import VitrineConfig, VitrineProduct, VitrineNews
        action = request.POST.get('action', 'save_config')

        # ── Produit : suppression ─────────────────────────────────────────────
        if action == 'delete_product':
            VitrineProduct.objects.filter(pk=request.POST.get('product_id')).delete()
            messages.success(request, 'Produit supprimé.')
            return redirect('web:vitrine-config')

        # ── Produit : ajout / modification ────────────────────────────────────
        if action in ('add_product', 'edit_product'):
            pk = request.POST.get('product_id')
            product = VitrineProduct.objects.get(pk=pk) if pk else VitrineProduct()
            product.name        = request.POST.get('name', '').strip()
            product.description = request.POST.get('description', '').strip()
            product.badge_label = request.POST.get('badge_label', '').strip()
            product.badge_style = request.POST.get('badge_style', 'badge-blue')
            product.price_label = request.POST.get('price_label', 'Sur devis').strip()
            product.is_active   = request.POST.get('is_active') == 'on'
            try:
                product.order = int(request.POST.get('order', 0))
            except ValueError:
                product.order = 0
            if request.FILES.get('image'):
                product.image = request.FILES['image']
            elif request.POST.get('remove_image') == 'on' and product.image:
                product.image.delete(save=False)
                product.image = None
            product.save()
            messages.success(request,
                f'Produit « {product.name} » {"modifié" if pk else "ajouté"}.')
            return redirect('web:vitrine-config')

        # ── Actualité : suppression ───────────────────────────────────────────
        if action == 'delete_news':
            VitrineNews.objects.filter(pk=request.POST.get('news_id')).delete()
            messages.success(request, 'Actualité supprimée.')
            return redirect('web:vitrine-config')

        # ── Actualité : ajout / modification ──────────────────────────────────
        if action in ('add_news', 'edit_news'):
            pk   = request.POST.get('news_id')
            news = VitrineNews.objects.get(pk=pk) if pk else VitrineNews()
            news.date_label  = request.POST.get('date_label', '').strip()
            news.title       = request.POST.get('title', '').strip()
            news.text        = request.POST.get('text', '').strip()
            news.is_featured = request.POST.get('is_featured') == 'on'
            news.is_active   = request.POST.get('is_active') == 'on'
            try:
                news.order = int(request.POST.get('order', 0))
            except ValueError:
                news.order = 0
            # Image
            if request.FILES.get('image'):
                news.image = request.FILES['image']
            elif request.POST.get('remove_image') == 'on' and news.image:
                news.image.delete(save=False)
                news.image = None
            news.save()
            messages.success(request,
                f'Actualité « {news.title[:40]} » {"modifiée" if pk else "ajoutée"}.')
            return redirect('web:vitrine-config')

        # ── Sauvegarde config vitrine (textes) ────────────────────────────────
        config = VitrineConfig.get_config()
        fields = [
            'hero_eyebrow', 'hero_title_1', 'hero_title_2', 'hero_title_3',
            'hero_description',
            'stat1_value', 'stat1_label',
            'stat2_value', 'stat2_label',
            'stat3_value', 'stat3_label',
            'service1_title', 'service1_desc',
            'service2_title', 'service2_desc',
            'service3_title', 'service3_desc',
            'service4_title', 'service4_desc',
            'kpi1_value', 'kpi1_label',
            'kpi2_value', 'kpi2_label',
            'kpi3_value', 'kpi3_label',
            'kpi4_value', 'kpi4_label',
            'contact_email', 'contact_phone', 'contact_address', 'footer_text',
        ]
        for field in fields:
            val = request.POST.get(field, '').strip()
            if val:
                setattr(config, field, val)
        config.updated_by = request.user
        config.save()
        messages.success(request, 'Page vitrine mise à jour avec succès.')
        return redirect('web:vitrine-config')


class VitrineView(View):
    def get(self, request):
        is_preview = request.GET.get('preview') == '1'
        if request.user.is_authenticated and not is_preview:
            return _redirect_by_role(request.user)
        from apps.config.models import VitrineConfig, VitrineProduct, VitrineNews
        config   = VitrineConfig.get_config()
        products = VitrineProduct.objects.filter(is_active=True)
        # Article à la une + articles secondaires actifs
        featured = VitrineNews.objects.filter(is_active=True, is_featured=True).first()
        news_list = VitrineNews.objects.filter(
            is_active=True, is_featured=False
        )[:2]
        return render(request, 'web/vitrine.html', {
            'config':     config,
            'products':   products,
            'featured':   featured,
            'news_list':  news_list,
            'is_preview': is_preview,
        })


# class VitrineConfigView(AdminOnlyMixin, View):
#     template_name = 'web/config/vitrine_config.html'

#     def get(self, request):
#         from apps.config.models import VitrineConfig, VitrineProduct
#         config   = VitrineConfig.get_config()
#         products = VitrineProduct.objects.all()
#         return render(request, self.template_name, {
#             'config':   config,
#             'products': products,
#         })

#     def post(self, request):
#         from apps.config.models import VitrineConfig, VitrineProduct
#         action = request.POST.get('action', 'save_config')

#         # ── Suppression d'un produit ──────────────────────────────────────────
#         if action == 'delete_product':
#             pk = request.POST.get('product_id')
#             VitrineProduct.objects.filter(pk=pk).delete()
#             messages.success(request, 'Produit supprimé.')
#             return redirect('web:vitrine-config')

#         # ── Ajout / modification d'un produit ─────────────────────────────────
#         if action in ('add_product', 'edit_product'):
#             pk = request.POST.get('product_id')
#             if pk:
#                 product = VitrineProduct.objects.get(pk=pk)
#             else:
#                 product = VitrineProduct()

#             product.name        = request.POST.get('name', '').strip()
#             product.description = request.POST.get('description', '').strip()
#             product.badge_label = request.POST.get('badge_label', '').strip()
#             product.badge_style = request.POST.get('badge_style', 'badge-blue')
#             product.price_label = request.POST.get('price_label', 'Sur devis').strip()
#             product.is_active   = request.POST.get('is_active') == 'on'
#             try:
#                 product.order = int(request.POST.get('order', 0))
#             except ValueError:
#                 product.order = 0

#             # Image — nouvelle upload ou conservation
#             if request.FILES.get('image'):
#                 product.image = request.FILES['image']
#             elif request.POST.get('remove_image') == 'on' and product.image:
#                 product.image.delete(save=False)
#                 product.image = None

#             product.save()
#             messages.success(
#                 request,
#                 f'Produit « {product.name} » {"modifié" if pk else "ajouté"}.'
#             )
#             return redirect('web:vitrine-config')

#         # ── Sauvegarde config vitrine ─────────────────────────────────────────
#         config = VitrineConfig.get_config()
#         fields = [
#             'hero_eyebrow', 'hero_title_1', 'hero_title_2', 'hero_title_3',
#             'hero_description',
#             'stat1_value', 'stat1_label',
#             'stat2_value', 'stat2_label',
#             'stat3_value', 'stat3_label',
#             'service1_title', 'service1_desc',
#             'service2_title', 'service2_desc',
#             'service3_title', 'service3_desc',
#             'service4_title', 'service4_desc',
#             'kpi1_value', 'kpi1_label',
#             'kpi2_value', 'kpi2_label',
#             'kpi3_value', 'kpi3_label',
#             'kpi4_value', 'kpi4_label',
#             'news1_date', 'news1_title', 'news1_text',
#             'news2_date', 'news2_title',
#             'news3_date', 'news3_title',
#             'contact_email', 'contact_phone', 'contact_address', 'footer_text',
#         ]
#         for field in fields:
#             val = request.POST.get(field, '').strip()
#             if val:
#                 setattr(config, field, val)

#         config.updated_by = request.user
#         config.save()
#         messages.success(request, 'Page vitrine mise à jour avec succès.')
#         return redirect('web:vitrine-config')


# class VitrineView(View):
#     def get(self, request):
#         # ?preview=1 permet à l'admin de voir la vitrine sans être redirigé
#         is_preview = request.GET.get('preview') == '1'
#         if request.user.is_authenticated and not is_preview:
#             return _redirect_by_role(request.user)
#         from apps.config.models import VitrineConfig, VitrineProduct
#         config   = VitrineConfig.get_config()
#         products = VitrineProduct.objects.filter(is_active=True)
#         return render(request, 'web/vitrine.html', {
#             'config':     config,
#             'products':   products,
#             'is_preview': is_preview,
#         })


