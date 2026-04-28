from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import ListView, CreateView, UpdateView

from .forms import StaffProfileForm
from .models import StaffProfile
from django.contrib.auth.mixins import LoginRequiredMixin

User = get_user_model()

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
    
# Ajouter ce mixin après HRAccessMixin
class HRDocumentAccessMixin(RoleRequiredMixin):
    """Documents RH — admin + RH + secrétaire."""
    allowed_roles = ['admin', 'hr', 'secretary']

class HRStaffListView(HRDocumentAccessMixin, ListView):  # ← ajouter HRDocumentAccessMixin
    model               = StaffProfile
    template_name       = 'web/hr/staff_list.html'
    context_object_name = 'staff_members'
    paginate_by         = 20

    def get_queryset(self):
        qs = StaffProfile.objects.select_related('user').order_by(
            'user__last_name', 'user__first_name'
        )
        q          = self.request.GET.get('q')
        status     = self.request.GET.get('status')
        department = self.request.GET.get('department')

        if q:
            qs = qs.filter(
                Q(employee_id__icontains=q)      |
                Q(job_title__icontains=q)         |
                Q(department__icontains=q)        |
                Q(user__first_name__icontains=q)  |
                Q(user__last_name__icontains=q)   |
                Q(user__email__icontains=q)
            )
        if status:
            qs = qs.filter(status=status)
        if department:
            qs = qs.filter(department__icontains=department)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['status_choices'] = StaffProfile.STATUS_CHOICES
        return ctx

class HRStaffCreateView(CreateView):
    model = StaffProfile
    form_class = StaffProfileForm
    template_name = "web/hr/staff_form.html"
    success_url = reverse_lazy("web:hr-staff-list")

    def form_valid(self, form):
        email = form.cleaned_data["email"]
        first_name = form.cleaned_data["first_name"]
        last_name = form.cleaned_data["last_name"]

        user = User.objects.create(
            first_name=first_name,
            last_name=last_name,
            email=email,
            role="admin",  # adapte si tu veux un autre rôle par défaut
            is_active=True,
            password=make_password("12345678"),
        )

        if hasattr(user, "phone"):
            user.phone = form.cleaned_data.get("phone", "").strip()
            user.save(update_fields=["phone"])

        form.instance.user = user
        response = super().form_valid(form)
        messages.success(self.request, "Employé créé avec succès.")
        return response


class HRStaffUpdateView(UpdateView):
    model = StaffProfile
    form_class = StaffProfileForm
    template_name = "web/hr/staff_form.html"
    context_object_name = "staff"
    success_url = reverse_lazy("web:hr-staff-list")

    def form_valid(self, form):
        messages.success(self.request, "Employé mis à jour avec succès.")
        return super().form_valid(form)
    

from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages

from .models import StaffProfile


def staff_update_view(request, pk):
    staff = get_object_or_404(StaffProfile, pk=pk)

    if request.method == "POST":
        data = request.POST

        staff.job_title = data.get("job_title", "")
        staff.department = data.get("department", "")
        staff.contract_type = data.get("contract_type", staff.contract_type)
        staff.base_salary = data.get("base_salary") or 0
        staff.hire_date = data.get("hire_date") or None
        staff.end_date = data.get("end_date") or None
        staff.phone_pro = data.get("phone_pro", "")
        staff.national_id = data.get("national_id", "")
        staff.cnps_number = data.get("cnps_number", "")
        staff.bank_name = data.get("bank_name", "")
        staff.bank_account = data.get("bank_account", "")
        staff.emergency_contact_name = data.get("emergency_contact_name", "")
        staff.emergency_contact_phone = data.get("emergency_contact_phone", "")
        staff.notes = data.get("notes", "")

        staff.save()

        messages.success(request, "Employé modifié avec succès.")
        return redirect("web:staff-detail", pk=staff.pk)

    context = {
        "staff": staff,
        "is_edit": True,
        "data": {
            "user": str(staff.user.pk),
            "job_title": staff.job_title or "",
            "department": staff.department or "",
            "contract_type": staff.contract_type or "",
            "base_salary": int(staff.base_salary) if staff.base_salary is not None else "",
            "hire_date": staff.hire_date.isoformat() if staff.hire_date else "",
            "end_date": staff.end_date.isoformat() if staff.end_date else "",
            "phone_pro": staff.phone_pro or "",
            "national_id": staff.national_id or "",
            "cnps_number": staff.cnps_number or "",
            "bank_name": staff.bank_name or "",
            "bank_account": staff.bank_account or "",
            "emergency_contact_name": staff.emergency_contact_name or "",
            "emergency_contact_phone": staff.emergency_contact_phone or "",
            "notes": staff.notes or "",
        },
    }

    return render(request, "web/hr/staff_form.html", context)