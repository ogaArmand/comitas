from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from django.utils import timezone
from datetime import date, timedelta, datetime

from .models import Specialty, DoctorProfile, DoctorAvailability, DoctorSlot
from .serializers import (
    SpecialtySerializer, DoctorProfileSerializer,
    DoctorAvailabilitySerializer, DoctorSlotSerializer,
)


class SpecialtyViewSet(viewsets.ReadOnlyModelViewSet):
    """Liste des spécialités médicales."""
    queryset           = Specialty.objects.filter(is_active=True)
    serializer_class   = SpecialtySerializer
    permission_classes = [permissions.AllowAny]


class DoctorProfileViewSet(viewsets.ModelViewSet):
    """Profils médecins avec leurs disponibilités."""
    queryset         = DoctorProfile.objects.filter(is_active=True).prefetch_related(
        'specialties', 'availabilities'
    )
    serializer_class = DoctorProfileSerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve', 'available_slots']:
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    @action(detail=False, methods=['get'], url_path='by-specialty')
    def by_specialty(self, request):
        """Retourne les médecins d'une spécialité donnée."""
        specialty_id   = request.query_params.get('specialty_id')
        consult_type   = request.query_params.get('consult_type')  # teleconsult | home_visit
        qs = self.get_queryset()
        if specialty_id:
            qs = qs.filter(specialties__id=specialty_id)
        if consult_type == 'teleconsult':
            qs = qs.filter(consultation_types__in=['teleconsult', 'both'])
        elif consult_type == 'home_visit':
            qs = qs.filter(consultation_types__in=['home_visit', 'both'])
        return Response(DoctorProfileSerializer(qs, many=True).data)

    @action(detail=True, methods=['get'], url_path='available-slots')
    def available_slots(self, request, pk=None):
        """
        Retourne les créneaux disponibles d'un médecin sur les 14 prochains jours.
        Paramètres optionnels : start_date, end_date (format YYYY-MM-DD)
        """
        doctor = self.get_object()
        try:
            start = date.fromisoformat(
                request.query_params.get('start_date', str(date.today()))
            )
            end = date.fromisoformat(
                request.query_params.get('end_date',
                    str(date.today() + timedelta(days=14)))
            )
        except ValueError:
            return Response(
                {'detail': 'Format de date invalide. Utilisez YYYY-MM-DD.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        slots_by_date = {}
        current = start
        while current <= end:
            day_of_week = current.weekday()
            availabilities = doctor.availabilities.filter(
                day_of_week=day_of_week, is_active=True
            )
            # Récupérer les créneaux déjà réservés ce jour
            booked_times = set(
                DoctorSlot.objects.filter(
                    doctor=doctor, date=current,
                    status__in=['booked', 'blocked']
                ).values_list('start_time', flat=True)
            )
            day_slots = []
            for avail in availabilities:
                for slot_time in avail.generate_slots(current):
                    if slot_time not in booked_times:
                        # Ne pas proposer les créneaux passés pour aujourd'hui
                        if current == date.today():
                            now = timezone.now().time()
                            if slot_time <= now:
                                continue
                        day_slots.append({
                            'time':     slot_time.strftime('%H:%M'),
                            'duration': avail.slot_duration_minutes,
                        })
            if day_slots:
                slots_by_date[str(current)] = day_slots
            current += timedelta(days=1)

        return Response({
            'doctor_id':   str(doctor.id),
            'doctor_name': doctor.full_name,
            'slots':       slots_by_date,
        })


class DoctorAvailabilityViewSet(viewsets.ModelViewSet):
    """Gestion des plages horaires d'un médecin."""
    queryset         = DoctorAvailability.objects.all()
    serializer_class = DoctorAvailabilitySerializer

    def get_queryset(self):
        doctor_id = self.kwargs.get('doctor_pk')
        if doctor_id:
            return self.queryset.filter(doctor_id=doctor_id)
        return self.queryset
