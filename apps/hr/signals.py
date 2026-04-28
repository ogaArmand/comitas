from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.accounting.models import ThirdParty
from .models import StaffProfile


@receiver(post_save, sender=StaffProfile)
def sync_employee_third_party(sender, instance, created, **kwargs):
    user = instance.user
    if not user:
        return

    code = instance.employee_id or f"EMP-{str(user.id)[:8]}"
    full_name = getattr(user, "full_name", "").strip()
    if not full_name:
        full_name = f"{getattr(user, 'first_name', '')} {getattr(user, 'last_name', '')}".strip()
    if not full_name:
        full_name = getattr(user, "email", "Employé")

    third_party, _ = ThirdParty.objects.get_or_create(
        linked_user=user,
        third_party_type=ThirdParty.EMPLOYEE,
        defaults={
            "code": code,
            "name": full_name,
            "phone": instance.phone_pro or getattr(user, "phone", "") or "",
            "email": getattr(user, "email", "") or "",
            "address": instance.address or "",
            "is_active": instance.status == StaffProfile.ACTIVE,
        }
    )

    changed = False

    if third_party.code != code:
        third_party.code = code
        changed = True

    if third_party.name != full_name:
        third_party.name = full_name
        changed = True

    phone = instance.phone_pro or getattr(user, "phone", "") or ""
    if third_party.phone != phone:
        third_party.phone = phone
        changed = True

    email = getattr(user, "email", "") or ""
    if third_party.email != email:
        third_party.email = email
        changed = True

    if third_party.address != (instance.address or ""):
        third_party.address = instance.address or ""
        changed = True

    is_active = instance.status == StaffProfile.ACTIVE
    if third_party.is_active != is_active:
        third_party.is_active = is_active
        changed = True

    if changed:
        third_party.save()