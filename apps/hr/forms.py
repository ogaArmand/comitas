from django import forms
from django.contrib.auth import get_user_model

from .models import StaffProfile

User = get_user_model()


class StaffProfileForm(forms.ModelForm):
    first_name = forms.CharField(max_length=150, label="Prénom")
    last_name = forms.CharField(max_length=150, label="Nom")
    email = forms.EmailField(label="Email")
    phone = forms.CharField(max_length=30, required=False, label="Téléphone personnel")

    class Meta:
        model = StaffProfile
        fields = [
            "first_name",
            "last_name",
            "email",
            "phone",
            "employee_id",
            "job_title",
            "department",
            "contract_type",
            "status",
            "hire_date",
            "end_date",
            "base_salary",
            "phone_pro",
            "address",
            "emergency_contact_name",
            "emergency_contact_phone",
            "national_id",
            "cnps_number",
            "bank_name",
            "bank_account",
            "notes",
        ]
        widgets = {
            "hire_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
            "address": forms.Textarea(attrs={"rows": 3}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        user = getattr(self.instance, "user", None)
        if user:
            self.fields["first_name"].initial = user.first_name
            self.fields["last_name"].initial = user.last_name
            self.fields["email"].initial = user.email
            self.fields["phone"].initial = getattr(user, "phone", "") or ""

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        qs = User.objects.filter(email__iexact=email)
        if self.instance.pk and self.instance.user_id:
            qs = qs.exclude(pk=self.instance.user_id)
        if qs.exists():
            raise forms.ValidationError("Un utilisateur avec cet email existe déjà.")
        return email

    def save(self, commit=True):
        profile = super().save(commit=False)
        user = profile.user

        user.first_name = self.cleaned_data["first_name"].strip()
        user.last_name = self.cleaned_data["last_name"].strip()
        user.email = self.cleaned_data["email"].strip().lower()

        if hasattr(user, "phone"):
            user.phone = self.cleaned_data.get("phone", "").strip()

        if commit:
            user.save()
            profile.user = user
            profile.save()

        return profile