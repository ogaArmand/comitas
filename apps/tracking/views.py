from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.authentication import SessionAuthentication
from django.shortcuts import get_object_or_404
from django.utils import timezone
from .models import AgentTracking
from apps.appointments.models import Appointment
import math


def _estimate_eta(agent_lat, agent_lng, patient_lat, patient_lng):
    if not all([agent_lat, agent_lng, patient_lat, patient_lng]):
        return None
    R    = 6371
    dlat = math.radians(float(patient_lat) - float(agent_lat))
    dlng = math.radians(float(patient_lng) - float(agent_lng))
    a    = (math.sin(dlat / 2) ** 2 +
            math.cos(math.radians(float(agent_lat))) *
            math.cos(math.radians(float(patient_lat))) *
            math.sin(dlng / 2) ** 2)
    distance_km = R * 2 * math.asin(math.sqrt(a))
    return max(round((distance_km / 30) * 60), 1)


# ── Agent : mettre à jour position + statut ───────────────────────────────────
@api_view(['POST'])
@authentication_classes([JWTAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def agent_update_position(request, appointment_id):
    appointment = get_object_or_404(Appointment, id=appointment_id)

    if not hasattr(request.user, 'agent_profile'):
        return Response({'detail': 'Accès réservé aux agents.'}, status=403)

    agent = request.user.agent_profile
    if appointment.agent != agent:
        return Response({'detail': 'Vous n\'êtes pas assigné à ce RDV.'}, status=403)

    lat            = request.data.get('latitude')
    lng            = request.data.get('longitude')
    is_active      = request.data.get('is_active', True)
    mission_status = request.data.get('mission_status', AgentTracking.STATUS_EN_ROUTE)

    tracking, _ = AgentTracking.objects.get_or_create(
        appointment=appointment,
        defaults={'agent': agent}
    )

    tracking.is_active      = is_active
    tracking.agent_latitude  = lat
    tracking.agent_longitude = lng
    tracking.mission_status  = mission_status

    if is_active and lat and lng:
        tracking.eta_minutes = _estimate_eta(
            lat, lng,
            appointment.patient_latitude,
            appointment.patient_longitude,
        )

    tracking.save()
    return Response({
        'status':         'ok',
        'is_active':      tracking.is_active,
        'mission_status': tracking.mission_status,
        'eta_minutes':    tracking.eta_minutes,
    })


# ── Agent : signaler une alerte ───────────────────────────────────────────────
@api_view(['POST'])
@authentication_classes([JWTAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def agent_send_alert(request, appointment_id):
    appointment = get_object_or_404(Appointment, id=appointment_id)

    if not hasattr(request.user, 'agent_profile'):
        return Response({'detail': 'Accès réservé aux agents.'}, status=403)

    tracking, _ = AgentTracking.objects.get_or_create(
        appointment=appointment,
        defaults={'agent': request.user.agent_profile}
    )

    alert_type    = request.data.get('alert_type', AgentTracking.ALERT_URGENCY)
    alert_message = request.data.get('message', '')

    tracking.alert_type    = alert_type
    tracking.alert_message = alert_message
    tracking.alert_at      = timezone.now()
    tracking.save()

    return Response({
        'status':      'ok',
        'alert_type':  tracking.alert_type,
        'alert_at':    tracking.alert_at.isoformat(),
    })


# ── Agent : effacer l'alerte ──────────────────────────────────────────────────
@api_view(['POST'])
@authentication_classes([JWTAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def agent_clear_alert(request, appointment_id):
    appointment = get_object_or_404(Appointment, id=appointment_id)
    tracking    = get_object_or_404(AgentTracking, appointment=appointment)
    tracking.alert_type    = AgentTracking.ALERT_NONE
    tracking.alert_message = ''
    tracking.save()
    return Response({'status': 'ok'})


# ── Patient / Médecin : consulter la position ─────────────────────────────────
@api_view(['GET'])
@authentication_classes([JWTAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def get_tracking(request, appointment_id):
    appointment = get_object_or_404(Appointment, id=appointment_id)
    user        = request.user

    is_staff   = user.is_staff or getattr(user, 'role', '') in (
        'admin', 'secretary', 'doctor')
    is_patient = (appointment.created_by == user or
                  (appointment.patient and hasattr(user, 'patient_profile') and
                   appointment.patient == user.patient_profile))

    if not (is_staff or is_patient):
        return Response({'detail': 'Accès refusé.'}, status=403)

    try:
        tracking = appointment.tracking
    except AgentTracking.DoesNotExist:
        return Response({
            'is_active':      False,
            'mission_status': AgentTracking.STATUS_IDLE,
            'alert_type':     AgentTracking.ALERT_NONE,
            'agent_latitude':  None,
            'agent_longitude': None,
            'eta_minutes':     None,
            'agent_name':      None,
        })

    return Response({
        'is_active':       tracking.is_active,
        'mission_status':  tracking.mission_status,
        'alert_type':      tracking.alert_type,
        'alert_message':   tracking.alert_message,
        'agent_latitude':  float(tracking.agent_latitude)  if tracking.agent_latitude  else None,
        'agent_longitude': float(tracking.agent_longitude) if tracking.agent_longitude else None,
        'eta_minutes':     tracking.eta_minutes,
        'agent_name':      tracking.agent.full_name,
        'updated_at':      tracking.updated_at.isoformat(),
    })


# ── Admin/Gérant : tous les agents actifs ────────────────────────────────────
@api_view(['GET'])
@authentication_classes([JWTAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def get_all_active_agents(request):
    user = request.user
    if not (user.is_staff or getattr(user, 'role', '') in ('admin', 'secretary')):
        return Response({'detail': 'Accès réservé au staff.'}, status=403)

    trackings = AgentTracking.objects.filter(
        is_active=True,
        agent_latitude__isnull=False,
    ).select_related('agent__user', 'appointment__patient')

    data = []
    for t in trackings:
        data.append({
            'agent_id':        str(t.agent.id),
            'agent_name':      t.agent.full_name,
            'appointment_id':  str(t.appointment_id),
            'patient_name':    str(t.appointment.patient) if t.appointment.patient else 'En attente',
            'agent_latitude':  float(t.agent_latitude),
            'agent_longitude': float(t.agent_longitude),
            'mission_status':  t.mission_status,
            'alert_type':      t.alert_type,
            'alert_message':   t.alert_message,
            'eta_minutes':     t.eta_minutes,
            'updated_at':      t.updated_at.isoformat(),
        })

    return Response(data)