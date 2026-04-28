from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from django.db.models import Count, Q

from apps.patients.models import Patient
from apps.appointments.models import Appointment
from apps.consultations.models import Consultation


class DashboardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        today = timezone.now().date()

        total_patients      = Patient.objects.filter(is_active=True).count()
        today_appts         = Appointment.objects.filter(scheduled_at__date=today)
        today_count         = today_appts.count()
        home_visits_today   = today_appts.filter(appt_type='home_visit').count()
        consultations_month = Consultation.objects.filter(
            consulted_at__year=today.year,
            consulted_at__month=today.month,
        ).count()
        urgent_pending = Appointment.objects.filter(
            appt_type='urgent', status='pending'
        ).count()

        today_list = [
            {
                'id':           str(a.id),
                'patient_name': a.patient.full_name,
                'type_label':   a.get_appt_type_display(),
                'status':       a.status,
                'time':         a.scheduled_at.strftime('%H:%M'),
            }
            for a in today_appts.select_related('patient').order_by('scheduled_at')[:10]
        ]

        return Response({
            'total_patients':      total_patients,
            'today_appointments':  today_count,
            'home_visits_today':   home_visits_today,
            'consultations_month': consultations_month,
            'urgent_pending':      urgent_pending,
            'today_list':          today_list,
            'active_agents':       [],
        })
