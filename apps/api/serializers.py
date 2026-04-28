from rest_framework import serializers
from apps.patients.models import Patient
from apps.appointments.models import Appointment
from apps.consultations.models import Consultation, VitalSigns
from apps.prescriptions.models import Prescription, PrescriptionItem
from apps.invoices.models import Invoice, InvoiceItem
from apps.accounts.models import User


# ── Accounts ──────────────────────────────────────────────────────────────────
class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.ReadOnlyField()

    class Meta:
        model  = User
        fields = ['id', 'email', 'first_name', 'last_name', 'full_name',
                  'phone', 'role', 'avatar', 'is_active', 'created_at']
        read_only_fields = ['id', 'created_at']

class RegisterSerializer(serializers.ModelSerializer):
    password  = serializers.CharField(write_only=True, min_length=8)
    password2 = serializers.CharField(write_only=True)
    phone     = serializers.CharField(required=False, allow_blank=True, default='')
    role      = serializers.CharField(required=False, default='patient')

    class Meta:
        model  = User
        fields = ['email', 'first_name', 'last_name', 'phone', 'role',
                  'password', 'password2']

    def validate_phone(self, value):
        """Nettoyer le numéro — Flutter envoie déjà l'indicatif complet."""
        if not value:
            return value
        # Supprimer espaces et tirets
        value = value.replace(' ', '').replace('-', '')
        # Vérifier format international
        if not value.startswith('+'):
            raise serializers.ValidationError(
                'Le numéro doit inclure l\'indicatif pays (ex: +225...).')
        return value

    def validate(self, data):
        if data['password'] != data.pop('password2'):
            raise serializers.ValidationError(
                {'password': 'Les mots de passe ne correspondent pas.'})
        return data

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)

# ── Patients ──────────────────────────────────────────────────────────────────
class PatientListSerializer(serializers.ModelSerializer):
    age = serializers.ReadOnlyField()

    class Meta:
        model  = Patient
        fields = ['id', 'reference', 'first_name', 'last_name', 'age',
                  'gender', 'phone', 'commune', 'city', 'is_active', 'created_at']


class PatientDetailSerializer(serializers.ModelSerializer):
    age = serializers.ReadOnlyField()

    class Meta:
        model  = Patient
        fields = '__all__'
        read_only_fields = ['id', 'reference', 'created_at', 'updated_at']


# ── Rendez-vous ───────────────────────────────────────────────────────────────
# APRÈS
class AppointmentSerializer(serializers.ModelSerializer):
    patient_name  = serializers.CharField(source='patient.full_name', read_only=True)
    doctor_name   = serializers.CharField(source='doctor.full_name', read_only=True)
    specialty_name = serializers.CharField(source='specialty.name', read_only=True)

    class Meta:
        model  = Appointment
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'consultation_fee']
        extra_kwargs = {
            'patient':     {'required': False, 'allow_null': True},
            'doctor_type': {'required': True},
            'at_center':   {'required': True},
            'appt_type':   {'required': True},
            'patient_latitude':  {'max_digits': 11, 'decimal_places': 7},
            'patient_longitude': {'max_digits': 11, 'decimal_places': 7},
        }
        

    def validate(self, data):
        # Si pas au centre, le GPS et le nom du lieu sont obligatoires
        at_center = data.get('at_center', True)
        if not at_center:
            if not data.get('patient_latitude') or not data.get('patient_longitude'):
                raise serializers.ValidationError({
                    'patient_latitude': 'Le GPS est obligatoire si la consultation n\'est pas au centre.'
                })
            if not data.get('patient_address'):
                raise serializers.ValidationError({
                    'patient_address': 'Le nom du lieu est obligatoire si la consultation n\'est pas au centre.'
                })
        return data

    def create(self, validated_data):
        from apps.config.models import PricingConfig
        # Calculer automatiquement le tarif à la création
        config = PricingConfig.get_config()
        validated_data['consultation_fee'] = config.calculate_fee(
            validated_data.get('doctor_type', 'local'),
            validated_data.get('at_center', False),
        )
        return super().create(validated_data)

# ── Signes vitaux ─────────────────────────────────────────────────────────────
class VitalSignsSerializer(serializers.ModelSerializer):
    bmi            = serializers.ReadOnlyField()
    blood_pressure = serializers.ReadOnlyField()

    class Meta:
        model  = VitalSigns
        fields = '__all__'
        read_only_fields = ['id', 'recorded_at']


# ── Consultation ──────────────────────────────────────────────────────────────
class ConsultationSerializer(serializers.ModelSerializer):
    vital_signs  = VitalSignsSerializer(required=False)
    patient_name = serializers.CharField(source='patient.full_name', read_only=True)
    doctor_name  = serializers.CharField(source='doctor.full_name', read_only=True)

    class Meta:
        model  = Consultation
        fields = '__all__'
        read_only_fields = ['id', 'reference', 'consulted_at', 'updated_at']

    def create(self, validated_data):
        vitals_data = validated_data.pop('vital_signs', None)
        if vitals_data:
            vitals = VitalSigns.objects.create(**vitals_data)
            validated_data['vital_signs'] = vitals
        return super().create(validated_data)


# ── Prescription ──────────────────────────────────────────────────────────────
class PrescriptionItemSerializer(serializers.ModelSerializer):
    class Meta:
        model  = PrescriptionItem
        fields = ['id', 'medication', 'dosage', 'duration', 'instructions', 'order']


class PrescriptionSerializer(serializers.ModelSerializer):
    items       = PrescriptionItemSerializer(many=True)
    doctor_name = serializers.CharField(source='doctor.full_name', read_only=True)

    class Meta:
        model  = Prescription
        fields = '__all__'
        read_only_fields = ['id', 'reference', 'created_at']

    def create(self, validated_data):
        items_data = validated_data.pop('items', [])
        prescription = Prescription.objects.create(**validated_data)
        for i, item in enumerate(items_data):
            PrescriptionItem.objects.create(prescription=prescription, order=i, **item)
        return prescription


# ── Facture ───────────────────────────────────────────────────────────────────
class InvoiceItemSerializer(serializers.ModelSerializer):
    total = serializers.ReadOnlyField()

    class Meta:
        model  = InvoiceItem
        fields = ['id', 'description', 'quantity', 'unit_price', 'total', 'order']


class InvoiceSerializer(serializers.ModelSerializer):
    items        = InvoiceItemSerializer(many=True)
    subtotal     = serializers.ReadOnlyField()
    tax_amount   = serializers.ReadOnlyField()
    total        = serializers.ReadOnlyField()
    patient_name = serializers.CharField(source='patient.full_name', read_only=True)

    class Meta:
        model  = Invoice
        fields = '__all__'
        read_only_fields = ['id', 'reference', 'created_at', 'updated_at']

    def create(self, validated_data):
        items_data = validated_data.pop('items', [])
        invoice = Invoice.objects.create(**validated_data)
        for i, item in enumerate(items_data):
            InvoiceItem.objects.create(invoice=invoice, order=i, **item)
        return invoice
