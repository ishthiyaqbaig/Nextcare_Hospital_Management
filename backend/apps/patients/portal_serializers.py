from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.appointments.models import Appointment, QueueToken, VisitType
from apps.billing.models import Invoice, InvoiceItem
from apps.common.pdf import format_ist_datetime
from apps.laboratory.models import LabReport
from apps.payments.models import Payment
from apps.prescriptions.models import Prescription, PrescriptionItem

from .models import Patient


class PatientPortalProfileSerializer(serializers.ModelSerializer):
    """Patient-facing self profile serializer excluding internal audit/linking metadata."""

    approximate_age = serializers.IntegerField(source="age_years_estimate", allow_null=True)
    sex = serializers.CharField(source="sex_at_registration", allow_null=True)
    phone = serializers.CharField(source="mobile_primary", allow_null=True)
    address_line = serializers.CharField(source="address_line_1", allow_null=True)
    village = serializers.CharField(source="village_or_locality", allow_null=True)
    mandal = serializers.CharField(source="mandal_or_taluk", allow_null=True)
    full_name = serializers.CharField(read_only=True)
    registered_at_ist = serializers.SerializerMethodField()

    class Meta:
        model = Patient
        fields = [
            "id",
            "uhid",
            "first_name",
            "middle_name",
            "last_name",
            "full_name",
            "date_of_birth",
            "approximate_age",
            "sex",
            "blood_group",
            "phone",
            "email",
            "preferred_language",
            "address_line",
            "village",
            "mandal",
            "district",
            "state",
            "pin_code",
            "identity_status",
            "registered_at",
            "registered_at_ist",
        ]

    def get_registered_at_ist(self, obj: Patient) -> str:
        return format_ist_datetime(obj.registered_at)


class PatientPortalAppointmentSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    doctor_name = serializers.SerializerMethodField()
    consultation_room_label = serializers.CharField(
        source="doctor.consultation_room_label", read_only=True
    )
    start_at_ist = serializers.SerializerMethodField()
    end_at_ist = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = [
            "id",
            "appointment_number",
            "appointment_date",
            "start_at",
            "end_at",
            "start_at_ist",
            "end_at_ist",
            "visit_type",
            "booking_source",
            "status",
            "remarks",
            "reject_reason",
            "cancel_reason",
            "department_name",
            "doctor_name",
            "consultation_room_label",
        ]

    def get_doctor_name(self, obj: Appointment) -> str:
        if obj.doctor_id and getattr(obj.doctor, "user", None):
            return obj.doctor.user.full_name
        return "Duty Physician"

    def get_start_at_ist(self, obj: Appointment) -> str:
        return format_ist_datetime(obj.start_at)

    def get_end_at_ist(self, obj: Appointment) -> str:
        return format_ist_datetime(obj.end_at)


class PatientPortalAppointmentRequestSerializer(serializers.Serializer):
    doctor_id = serializers.UUIDField()
    department_id = serializers.UUIDField(required=False, allow_null=True)
    start_at = serializers.DateTimeField()
    end_at = serializers.DateTimeField(required=False, allow_null=True)
    visit_type = serializers.ChoiceField(
        choices=VisitType.choices, required=False, default=VisitType.NEW
    )
    remarks = serializers.CharField(
        max_length=300, required=False, allow_blank=True, default=""
    )

    def validate_remarks(self, value: str) -> str:
        return (value or "").strip()


class PatientPortalAppointmentCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=500, allow_blank=False, trim_whitespace=True)


class PatientPortalQueueSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    doctor_name = serializers.SerializerMethodField()
    called_at_ist = serializers.SerializerMethodField()
    started_at_ist = serializers.SerializerMethodField()
    completed_at_ist = serializers.SerializerMethodField()

    class Meta:
        model = QueueToken
        fields = [
            "id",
            "token_number",
            "sequence_number",
            "queue_date",
            "department_name",
            "doctor_name",
            "counter_label",
            "status",
            "called_at",
            "called_at_ist",
            "started_at",
            "started_at_ist",
            "completed_at",
            "completed_at_ist",
        ]

    def get_doctor_name(self, obj: QueueToken) -> str:
        if obj.doctor_id and getattr(obj.doctor, "user", None):
            return obj.doctor.user.full_name
        return ""

    def get_called_at_ist(self, obj: QueueToken) -> str | None:
        return format_ist_datetime(obj.called_at) if obj.called_at else None

    def get_started_at_ist(self, obj: QueueToken) -> str | None:
        return format_ist_datetime(obj.started_at) if obj.started_at else None

    def get_completed_at_ist(self, obj: QueueToken) -> str | None:
        return format_ist_datetime(obj.completed_at) if obj.completed_at else None


class PatientPortalPrescriptionItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = PrescriptionItem
        fields = [
            "id",
            "line_number",
            "is_non_formulary",
            "non_formulary_reason",
            "medicine_name_snapshot",
            "generic_name_snapshot",
            "strength_snapshot",
            "dosage_form_snapshot",
            "dose",
            "dose_unit",
            "route",
            "frequency",
            "duration",
            "duration_unit",
            "instructions",
        ]


class PatientPortalPrescriptionSerializer(serializers.ModelSerializer):
    items = PatientPortalPrescriptionItemSerializer(many=True, read_only=True)
    finalized_at_ist = serializers.SerializerMethodField()

    class Meta:
        model = Prescription
        fields = [
            "id",
            "prescription_number",
            "status",
            "prescriber_name_snapshot",
            "department_name_snapshot",
            "clinical_instructions",
            "valid_until",
            "finalized_at",
            "finalized_at_ist",
            "non_formulary_review_confirmed",
            "items",
        ]

    def get_finalized_at_ist(self, obj: Prescription) -> str | None:
        return format_ist_datetime(obj.finalized_at) if obj.finalized_at else None


class PatientPortalLabReportSerializer(serializers.ModelSerializer):
    """Patient-safe projection of an already released laboratory report."""

    order_number = serializers.CharField(source="order.order_number", read_only=True)
    encounter_id = serializers.UUIDField(source="order.encounter_id", read_only=True, allow_null=True)
    release_date_ist = serializers.SerializerMethodField()
    results = serializers.SerializerMethodField()

    class Meta:
        model = LabReport
        fields = [
            "id",
            "report_number",
            "order_number",
            "encounter_id",
            "status",
            "released_at",
            "release_date_ist",
            "results",
        ]

    def get_release_date_ist(self, obj: LabReport) -> str | None:
        return format_ist_datetime(obj.released_at) if obj.released_at else None

    def get_results(self, obj: LabReport) -> list[dict]:
        # Views only provide reports whose current released version has a release timestamp.
        released_versions = [
            candidate
            for candidate in obj.versions.all()
            if candidate.released_at is not None and candidate.status == "released"
        ]
        version = max(released_versions, key=lambda candidate: candidate.version, default=None)
        return (version.snapshot or {}).get("results", []) if version else []


class PatientPortalInvoiceItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceItem
        fields = [
            "id",
            "line_number",
            "service_code",
            "description",
            "quantity",
            "unit_price",
            "discount_amount",
            "tax_amount",
            "net_amount",
        ]


class PatientPortalInvoiceSerializer(serializers.ModelSerializer):
    items = serializers.SerializerMethodField()
    finalized_at_ist = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = [
            "id",
            "invoice_number",
            "invoice_type",
            "gross_amount",
            "discount_amount",
            "tax_amount",
            "net_amount",
            "balance_due",
            "currency",
            "status",
            "finalized_at",
            "finalized_at_ist",
            "items",
        ]

    @extend_schema_field(PatientPortalInvoiceItemSerializer(many=True))
    def get_items(self, obj: Invoice):
        active_items = [item for item in obj.items.all() if item.is_active]
        return PatientPortalInvoiceItemSerializer(active_items, many=True).data

    def get_finalized_at_ist(self, obj: Invoice) -> str | None:
        return format_ist_datetime(obj.finalized_at) if obj.finalized_at else None


class PatientPortalPaymentSerializer(serializers.ModelSerializer):
    invoice_number = serializers.CharField(source="invoice.invoice_number", read_only=True)
    paid_at_ist = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = [
            "id",
            "payment_number",
            "receipt_number",
            "invoice_id",
            "invoice_number",
            "payment_method",
            "amount",
            "currency",
            "status",
            "paid_at",
            "paid_at_ist",
            "notes",
        ]

    def get_paid_at_ist(self, obj: Payment) -> str:
        return format_ist_datetime(obj.paid_at)


class PatientPortalOverviewSerializer(serializers.Serializer):
    """Real aggregated overview metrics for the authenticated patient."""

    profile = PatientPortalProfileSerializer()
    upcoming_appointments_count = serializers.IntegerField()
    active_queue_tokens_count = serializers.IntegerField()
    finalized_prescriptions_count = serializers.IntegerField()
    finalized_invoices_count = serializers.IntegerField()
    outstanding_balance_inr = serializers.DecimalField(max_digits=14, decimal_places=2)
    payments_count = serializers.IntegerField()
    total_paid_inr = serializers.DecimalField(max_digits=14, decimal_places=2)
    latest_appointment = PatientPortalAppointmentSerializer(allow_null=True)
    active_queue_token = PatientPortalQueueSerializer(allow_null=True)


class PatientPortalClinicalRecordsSerializer(serializers.Serializer):
    """Patient-safe projection of completed visit summaries, diagnoses, allergies, and follow-up documents."""

    patient_id = serializers.UUIDField()
    uhid = serializers.CharField()
    has_active_allergies = serializers.BooleanField()
    allergies = serializers.ListField(child=serializers.DictField())
    completed_encounters = serializers.ListField(child=serializers.DictField())
    follow_up_history = serializers.ListField(child=serializers.DictField())
    referrals = serializers.ListField(child=serializers.DictField())
    certificates = serializers.ListField(child=serializers.DictField())
