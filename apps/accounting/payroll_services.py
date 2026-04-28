from decimal import Decimal
from django.db import transaction
from django.core.exceptions import ValidationError
from .models import (
    PayrollProfile,
    PayrollComponent,
    PayrollRun,
    PayrollRunEmployee,
    Payslip,
    PayslipLine,
)

ZERO = Decimal("0.00")


def _compute_component_amount(component, base_salary):
    if component.calculation_method == PayrollComponent.FIXED:
        return Decimal(component.amount or 0)

    if component.calculation_method == PayrollComponent.PERCENTAGE:
        rate = Decimal(component.rate or 0)
        return (Decimal(base_salary or 0) * rate) / Decimal("100")

    return Decimal(component.amount or 0)





from decimal import Decimal
from django.db import transaction
from django.core.exceptions import ValidationError

from .models import PayrollProfile, PayrollRun, Payslip, PayslipLine, PayrollComponent, ThirdParty


def _get_or_create_employee_third_party(employee):
    third_party = ThirdParty.objects.filter(
        linked_user=employee,
        third_party_type=ThirdParty.EMPLOYEE,
        is_active=True,
    ).first()

    if third_party:
        return third_party

    full_name = getattr(employee, "full_name", "") or ""
    if not full_name:
        first_name = getattr(employee, "first_name", "") or ""
        last_name = getattr(employee, "last_name", "") or ""
        full_name = f"{first_name} {last_name}".strip()
    if not full_name:
        full_name = getattr(employee, "email", "Employé")

    return ThirdParty.objects.create(
        third_party_type=ThirdParty.EMPLOYEE,
        code=f"EMP-{str(employee.id)[:8]}",
        name=full_name,
        phone=getattr(employee, "phone", "") or "",
        email=getattr(employee, "email", "") or "",
        linked_user=employee,
        is_active=True,
    )


@transaction.atomic
def generate_payslip_for_employee(payroll_run: PayrollRun, employee):
    exists_elsewhere = Payslip.objects.filter(
        employee=employee,
        payroll_run__month=payroll_run.month,
        payroll_run__year=payroll_run.year,
    ).exclude(payroll_run=payroll_run).exists()

    if exists_elsewhere:
        raise ValidationError("Cet employé possède déjà un bulletin pour cette période.")

    payroll_profile = PayrollProfile.objects.filter(
        employee=employee,
        is_active=True
    ).first()

    if not payroll_profile:
        raise ValidationError("Aucun profil de paie actif trouvé pour cet employé.")

    third_party = payroll_profile.third_party or _get_or_create_employee_third_party(employee)

    payslip, created = Payslip.objects.get_or_create(
        payroll_run=payroll_run,
        employee=employee,
        defaults={
            "payroll_profile": payroll_profile,
            "third_party": third_party,
            "payment_method": payroll_profile.payment_method,
            "status": Payslip.DRAFT,
        }
    )

    if not created:
        payslip.lines.all().delete()

    payslip.payroll_profile = payroll_profile
    payslip.third_party = third_party
    payslip.payment_method = payroll_profile.payment_method
    payslip.status = Payslip.CALCULATED

    gross_salary = Decimal("0.00")
    taxable_salary = Decimal("0.00")
    employee_deductions = Decimal("0.00")
    employer_charges = Decimal("0.00")
    tax_deductions = Decimal("0.00")
    other_deductions = Decimal("0.00")

    position = 1

    # Ligne salaire de base
    base_salary = Decimal(payroll_profile.salary_base or 0)
    if base_salary > 0:
        PayslipLine.objects.create(
            payslip=payslip,
            component=None,
            code="BASE",
            label="Salaire de base",
            line_type=PayslipLine.EARNING,
            base_amount=base_salary,
            rate=Decimal("0.00"),
            amount=base_salary,
            position=position,
        )
        position += 1
        gross_salary += base_salary
        taxable_salary += base_salary

    components = PayrollComponent.objects.filter(is_active=True).order_by("component_type", "name")

    for component in components:
        amount = Decimal("0.00")
        base_amount = base_salary
        rate = Decimal(component.rate or 0)

        if component.calculation_method == PayrollComponent.FIXED:
            amount = Decimal(component.amount or 0)
        elif component.calculation_method == PayrollComponent.PERCENTAGE:
            amount = (base_amount * rate) / Decimal("100")
        else:
            continue

        if amount <= 0:
            continue

        PayslipLine.objects.create(
            payslip=payslip,
            component=component,
            code=component.code,
            label=component.label or component.name,
            line_type=component.component_type,
            base_amount=base_amount,
            rate=rate,
            amount=amount,
            position=position,
        )
        position += 1

        if component.component_type == PayrollComponent.EARNING:
            gross_salary += amount
            if component.is_taxable:
                taxable_salary += amount
        elif component.component_type == PayrollComponent.DEDUCTION:
            employee_deductions += amount
            other_deductions += amount
        elif component.component_type == PayrollComponent.EMPLOYER_CHARGE:
            employer_charges += amount
        elif component.component_type == PayrollComponent.TAX:
            tax_deductions += amount

    net_salary = gross_salary - employee_deductions - tax_deductions - other_deductions

    payslip.gross_salary = gross_salary
    payslip.taxable_salary = taxable_salary
    payslip.employee_deductions = employee_deductions
    payslip.employer_charges = employer_charges
    payslip.tax_deductions = tax_deductions
    payslip.other_deductions = other_deductions
    payslip.net_salary = net_salary
    payslip.save()

    return payslip



@transaction.atomic
def generate_payroll_run_payslips(payroll_run):
    profiles = PayrollProfile.objects.filter(is_active=True).select_related("employee", "third_party")
    payslips = []

    for profile in profiles:
        payslip = generate_payslip_for_employee(payroll_run, profile.employee)
        payslips.append(payslip)

    payroll_run.status = PayrollRun.CALCULATED
    payroll_run.save(update_fields=["status", "updated_at"])
    return payslips



@transaction.atomic
def generate_selected_payroll_run_payslips(payroll_run, launched_by=None):
    selected_items = (
        payroll_run.selected_employees
        .select_related("employee", "payroll_profile")
        .filter(is_selected=True, approved_by_dg=True)
    )

    if not selected_items.exists():
        raise ValueError("Aucun employé approuvé par le DG pour cette paie.")

    payslips = []

    for item in selected_items:
        payslip = generate_payslip_for_employee(payroll_run, item.employee)
        item.status = PayrollRunEmployee.GENERATED
        item.save(update_fields=["status", "updated_at"])
        payslips.append(payslip)

    payroll_run.status = PayrollRun.CALCULATED
    payroll_run.launched_by = launched_by
    from django.utils import timezone
    payroll_run.launched_at = timezone.now()
    payroll_run.save(update_fields=["status", "launched_by", "launched_at", "updated_at"])

    return payslips