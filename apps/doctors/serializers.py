from rest_framework import serializers
from .models import Specialty, DoctorProfile, DoctorAvailability, DoctorSlot
from datetime import date, timedelta


class SpecialtySerializer(serializers.ModelSerializer):
    class Meta:
        model  = Specialty
        fields = ['id', 'name', 'description', 'icon', 'order']


class DoctorAvailabilitySerializer(serializers.ModelSerializer):
    day_label = serializers.CharField(source='get_day_of_week_display', read_only=True)

    class Meta:
        model  = DoctorAvailability
        fields = ['id', 'day_of_week', 'day_label', 'start_time',
                  'end_time', 'slot_duration_minutes', 'is_active']


class DoctorProfileSerializer(serializers.ModelSerializer):
    specialties     = SpecialtySerializer(many=True, read_only=True)
    specialty_ids   = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Specialty.objects.all(),
        write_only=True, source='specialties'
    )
    availabilities      = DoctorAvailabilitySerializer(many=True, read_only=True)
    full_name           = serializers.ReadOnlyField()
    user_email          = serializers.CharField(source='user.email', read_only=True)
    doctor_type_display = serializers.CharField(
        source='get_doctor_type_display', read_only=True)

    class Meta:
        model  = DoctorProfile
        fields = [
            'id', 'full_name', 'user_email',
            'specialties', 'specialty_ids',
            'consultation_types', 'license_number', 'bio',
            'experience_years', 'consultation_fee', 'home_visit_fee',
            'availabilities', 'is_active',
            # ✅ Nouveaux champs
            'doctor_type', 'doctor_type_display', 'country',
        ]
        read_only_fields = ['id']


class DoctorSlotSerializer(serializers.ModelSerializer):
    doctor_name = serializers.CharField(source='doctor.full_name', read_only=True)

    class Meta:
        model  = DoctorSlot
        fields = ['id', 'doctor', 'doctor_name', 'date', 'start_time',
                  'end_time', 'status']


class AvailableSlotsSerializer(serializers.Serializer):
    """Sérialiseur pour retourner les créneaux disponibles d'un médecin sur une période."""
    doctor_id  = serializers.UUIDField()
    start_date = serializers.DateField(default=date.today)
    end_date   = serializers.DateField(
        default=lambda: date.today() + timedelta(days=14)
    )
