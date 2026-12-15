from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

from apps.administration.models import Department
from apps.assets.models import Asset, MaintenanceWorkOrder
from apps.common.models import BaseUUIDModel, DecoupledAuditableModel
from apps.hr.models import Employee
from apps.patients.models import Patient


class AmbulanceStatus(models.TextChoices):
    AVAILABLE = "available", "Available"
    ON_DUTY = "on_duty", "On Duty"
    DISPATCHED = "dispatched", "Dispatched"
    ON_TRIP = "on_trip", "On Active Trip"
    UNDER_MAINTENANCE = "under_maintenance", "Under Maintenance"
    UNAVAILABLE = "unavailable", "Unavailable"
    INACTIVE = "inactive", "Inactive"


class DriverDutyStatus(models.TextChoices):
    AVAILABLE = "available", "Available"
    ASSIGNED = "assigned", "Assigned"
    ON_TRIP = "on_trip", "On Trip"
    OFF_DUTY = "off_duty", "Off Duty"
    SUSPENDED = "suspended", "Suspended"


class RequestSource(models.TextChoices):
    EMERGENCY_DEPT = "emergency_dept", "Hospital Emergency Department"
    HOSPITAL_DEPT = "hospital_dept", "Hospital Department"
    PATIENT_ATTENDANT = "patient_attendant", "Patient / Attendant"
    EXTERNAL = "external", "External Emergency Request"
    STAFF = "staff", "Authorized Hospital Personnel"


class RequestPriority(models.TextChoices):
    CRITICAL = "critical", "Critical"
    HIGH = "high", "High"
    MEDIUM = "medium", "Medium"
    LOW = "low", "Low"


class EmergencyRequestStatus(models.TextChoices):
    NEW = "new", "New"
    PENDING = "pending", "Pending"
    ACCEPTED = "accepted", "Accepted"
    AMBULANCE_ASSIGNED = "ambulance_assigned", "Ambulance Assigned"
    DISPATCHED = "dispatched", "Dispatched"
    IN_PROGRESS = "in_progress", "In Progress"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class DispatchStatus(models.TextChoices):
    DISPATCHED = "dispatched", "Dispatched"
    ACTIVE = "active", "Active"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class TripStatus(models.TextChoices):
    SCHEDULED = "scheduled", "Scheduled"
    EN_ROUTE_PICKUP = "en_route_pickup", "En Route to Pickup"
    AT_PICKUP = "at_pickup", "At Pickup"
    IN_TRANSIT = "in_transit", "In Transit"
    ARRIVED_DESTINATION = "arrived_destination", "Arrived at Destination"
    COMPLETED = "completed", "Completed"
    INTERRUPTED = "interrupted", "Interrupted"
    CANCELLED = "cancelled", "Cancelled"


class TransportReason(models.TextChoices):
    EMERGENCY_ADMISSION = "emergency_admission", "Emergency Admission"
    INTER_HOSPITAL_TRANSFER = "inter_hospital_transfer", "Inter-Hospital Transfer"
    DISCHARGE_TRANSPORT = "discharge_transport", "Patient Discharge Transportation"
    DIAGNOSTIC_TRANSPORT = "diagnostic_transport", "Diagnostic Transportation"


class EquipmentInspectionStatus(models.TextChoices):
    OK = "ok", "Serviceable / OK"
    NEEDS_SERVICE = "needs_service", "Needs Service"
    MISSING = "missing", "Missing"
    DAMAGED = "damaged", "Damaged"


class ExpenseType(models.TextChoices):
    FUEL = "fuel", "Fuel"
    TOLL = "toll", "Toll"
    REPAIR = "repair", "Minor Repair"
    CLEANING = "cleaning", "Sanitization / Cleaning"
    OTHER = "other", "Other Operational Expense"


class AmbulanceMaintenanceType(models.TextChoices):
    PREVENTIVE = "preventive", "Preventive Maintenance"
    CORRECTIVE = "corrective", "Corrective Maintenance"
    INSPECTION = "inspection", "Vehicle Inspection"


class AmbulanceMaintenanceStatus(models.TextChoices):
    SCHEDULED = "scheduled", "Scheduled"
    IN_PROGRESS = "in_progress", "In Progress"
    PENDING_INSPECTION = "pending_inspection", "Pending Inspection"
    COMPLETED = "completed", "Completed"
    UNAVAILABLE = "unavailable", "Unavailable"


class ComplianceDocumentType(models.TextChoices):
    REGISTRATION = "registration", "Vehicle Registration"
    INSURANCE = "insurance", "Insurance"
    FITNESS = "fitness", "Fitness Certificate"
    PERMIT = "permit", "Permit"
    POLLUTION = "pollution", "Pollution Certificate"
    OTHER = "other", "Other Operational Document"


class ComplianceDocumentStatus(models.TextChoices):
    VALID = "valid", "Valid"
    EXPIRING_SOON = "expiring_soon", "Expiring Soon"
    EXPIRED = "expired", "Expired"
    RENEWED = "renewed", "Renewed"


class AmbulanceCategory(DecoupledAuditableModel):
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    requires_paramedic = models.BooleanField(default=False)
    min_staff_count = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "amb_categories"
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class AmbulanceVehicle(DecoupledAuditableModel):
    ambulance_code = models.CharField(max_length=40, unique=True)
    registration_number = models.CharField(max_length=40, unique=True)
    asset = models.OneToOneField(
        Asset,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ambulance_vehicle",
    )
    category = models.ForeignKey(
        AmbulanceCategory, on_delete=models.PROTECT, related_name="vehicles"
    )
    make = models.CharField(max_length=100, blank=True, default="")
    model_name = models.CharField(max_length=100, blank=True, default="")
    vehicle_type = models.CharField(max_length=80, blank=True, default="")
    manufacturing_year = models.PositiveSmallIntegerField(null=True, blank=True)
    registration_date = models.DateField(null=True, blank=True)
    capacity = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    status = models.CharField(
        max_length=24,
        choices=AmbulanceStatus.choices,
        default=AmbulanceStatus.AVAILABLE,
        db_index=True,
    )
    last_known_location = models.CharField(max_length=200, blank=True, default="")
    last_location_at = models.DateTimeField(null=True, blank=True)
    current_odometer = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)
    remarks = models.TextField(blank=True, default="")

    class Meta:
        db_table = "amb_vehicles"
        ordering = ["ambulance_code"]
        constraints = [
            models.UniqueConstraint(
                Lower("registration_number"),
                name="uq_amb_vehicle_reg_lower",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise ValidationError("Ambulance records cannot be hard-deleted; deactivate instead.")

    def __str__(self) -> str:
        return f"{self.ambulance_code} ({self.registration_number})"


class AmbulanceComplianceDocument(DecoupledAuditableModel):
    ambulance = models.ForeignKey(
        AmbulanceVehicle, on_delete=models.PROTECT, related_name="compliance_documents"
    )
    document_type = models.CharField(
        max_length=24,
        choices=ComplianceDocumentType.choices,
        default=ComplianceDocumentType.INSURANCE,
    )
    document_number = models.CharField(max_length=100)
    issuing_authority = models.CharField(max_length=140, blank=True, default="")
    issue_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField(db_index=True)
    is_mandatory = models.BooleanField(default=True)
    status = models.CharField(
        max_length=24,
        choices=ComplianceDocumentStatus.choices,
        default=ComplianceDocumentStatus.VALID,
        db_index=True,
    )
    remarks = models.TextField(blank=True, default="")

    class Meta:
        db_table = "amb_compliance_documents"
        ordering = ["expiry_date", "-created_at"]
        indexes = [
            models.Index(fields=["ambulance", "expiry_date"], name="idx_amb_doc_veh_exp"),
        ]

    def __str__(self) -> str:
        return f"{self.ambulance.ambulance_code} - {self.document_type} ({self.document_number})"


class AmbulanceDriverProfile(DecoupledAuditableModel):
    employee = models.OneToOneField(
        Employee, on_delete=models.PROTECT, related_name="ambulance_driver_profile"
    )
    licence_number = models.CharField(max_length=60, unique=True)
    licence_category = models.CharField(max_length=40, blank=True, default="HMV")
    licence_issue_date = models.DateField(null=True, blank=True)
    licence_expiry_date = models.DateField(db_index=True)
    duty_status = models.CharField(
        max_length=24,
        choices=DriverDutyStatus.choices,
        default=DriverDutyStatus.AVAILABLE,
        db_index=True,
    )
    assigned_ambulance = models.ForeignKey(
        AmbulanceVehicle,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_drivers",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "amb_driver_profiles"
        ordering = ["employee__employee_code"]

    def __str__(self) -> str:
        return f"{self.employee.employee_code} - {self.licence_number}"


class EmergencyTransportRequest(DecoupledAuditableModel):
    request_number = models.CharField(max_length=40, unique=True)
    source = models.CharField(
        max_length=32,
        choices=RequestSource.choices,
        default=RequestSource.EMERGENCY_DEPT,
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ambulance_requests",
    )
    source_emergency_visit = models.OneToOneField(
        "emergency.EmergencyVisit",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ambulance_transport_request",
    )
    patient_name = models.CharField(max_length=160, blank=True, default="")
    contact_person = models.CharField(max_length=160)
    contact_number = models.CharField(max_length=30)
    pickup_location = models.CharField(max_length=240)
    destination = models.CharField(max_length=240)
    emergency_description = models.TextField(blank=True, default="")
    priority = models.CharField(
        max_length=20,
        choices=RequestPriority.choices,
        default=RequestPriority.HIGH,
        db_index=True,
    )
    required_category = models.ForeignKey(
        AmbulanceCategory,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="emergency_requests",
    )
    required_medical_support = models.CharField(max_length=200, blank=True, default="")
    requested_at = models.DateTimeField(default=timezone.now, db_index=True)
    requested_by_id = models.UUIDField(null=True, blank=True, db_index=True)
    assigned_dispatcher_id = models.UUIDField(null=True, blank=True, db_index=True)
    status = models.CharField(
        max_length=24,
        choices=EmergencyRequestStatus.choices,
        default=EmergencyRequestStatus.NEW,
        db_index=True,
    )
    cancellation_reason = models.TextField(blank=True, default="")
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "amb_emergency_requests"
        ordering = ["-requested_at"]
        indexes = [
            models.Index(fields=["status", "priority"], name="idx_amb_req_stat_prio"),
        ]

    def delete(self, *args, **kwargs):
        raise ValidationError("Emergency requests cannot be hard-deleted; cancel instead.")

    def __str__(self) -> str:
        return f"{self.request_number} ({self.priority} - {self.status})"


class AmbulanceDispatch(DecoupledAuditableModel):
    dispatch_number = models.CharField(max_length=40, unique=True)
    emergency_request = models.OneToOneField(
        EmergencyTransportRequest,
        on_delete=models.PROTECT,
        related_name="dispatch",
    )
    ambulance = models.ForeignKey(
        AmbulanceVehicle, on_delete=models.PROTECT, related_name="dispatches"
    )
    driver = models.ForeignKey(
        AmbulanceDriverProfile, on_delete=models.PROTECT, related_name="dispatches"
    )
    supporting_staff = models.ManyToManyField(
        Employee, related_name="ambulance_dispatches", blank=True
    )
    dispatcher_id = models.UUIDField(null=True, blank=True, db_index=True)
    dispatched_at = models.DateTimeField(default=timezone.now, db_index=True)
    priority = models.CharField(
        max_length=20,
        choices=RequestPriority.choices,
        default=RequestPriority.HIGH,
    )
    notes = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=20,
        choices=DispatchStatus.choices,
        default=DispatchStatus.DISPATCHED,
        db_index=True,
    )

    class Meta:
        db_table = "amb_dispatches"
        ordering = ["-dispatched_at"]

    def delete(self, *args, **kwargs):
        raise ValidationError("Dispatch records cannot be hard-deleted.")

    def __str__(self) -> str:
        return f"{self.dispatch_number} -> {self.ambulance.ambulance_code}"


class AmbulanceTrip(DecoupledAuditableModel):
    trip_number = models.CharField(max_length=40, unique=True)
    dispatch = models.OneToOneField(
        AmbulanceDispatch, on_delete=models.PROTECT, related_name="trip"
    )
    ambulance = models.ForeignKey(
        AmbulanceVehicle, on_delete=models.PROTECT, related_name="trips"
    )
    driver = models.ForeignKey(
        AmbulanceDriverProfile, on_delete=models.PROTECT, related_name="trips"
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ambulance_trips",
    )
    pickup_location = models.CharField(max_length=240)
    destination = models.CharField(max_length=240)
    status = models.CharField(
        max_length=24,
        choices=TripStatus.choices,
        default=TripStatus.SCHEDULED,
        db_index=True,
    )
    dispatched_at = models.DateTimeField(default=timezone.now)
    pickup_at = models.DateTimeField(null=True, blank=True)
    arrived_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    start_odometer = models.PositiveIntegerField(null=True, blank=True)
    end_odometer = models.PositiveIntegerField(null=True, blank=True)
    distance_km = models.PositiveIntegerField(null=True, blank=True)
    cancellation_reason = models.TextField(blank=True, default="")
    interruption_reason = models.TextField(blank=True, default="")
    remarks = models.TextField(blank=True, default="")

    class Meta:
        db_table = "amb_trips"
        ordering = ["-dispatched_at"]
        indexes = [
            models.Index(fields=["ambulance", "status"], name="idx_amb_trip_veh_stat"),
            models.Index(fields=["driver", "status"], name="idx_amb_trip_drv_stat"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_odometer__isnull=True)
                | models.Q(start_odometer__isnull=True)
                | models.Q(end_odometer__gte=models.F("start_odometer")),
                name="ck_amb_trip_odometer_order",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise ValidationError("Trip records cannot be hard-deleted.")

    def __str__(self) -> str:
        return f"{self.trip_number} ({self.status})"


class AmbulanceLocationUpdate(BaseUUIDModel):
    ambulance = models.ForeignKey(
        AmbulanceVehicle, on_delete=models.PROTECT, related_name="location_updates"
    )
    trip = models.ForeignKey(
        AmbulanceTrip,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="location_updates",
    )
    location_label = models.CharField(max_length=240)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    recorded_at = models.DateTimeField(default=timezone.now, db_index=True)
    recorded_by_id = models.UUIDField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "amb_location_updates"
        ordering = ["-recorded_at"]

    def __str__(self) -> str:
        return f"{self.ambulance.ambulance_code} @ {self.location_label}"


class PatientTransportRecord(DecoupledAuditableModel):
    transport_number = models.CharField(max_length=40, unique=True)
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="transport_records"
    )
    emergency_request = models.ForeignKey(
        EmergencyTransportRequest,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="patient_transports",
    )
    trip = models.ForeignKey(
        AmbulanceTrip,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="patient_transports",
    )
    transport_reason = models.CharField(
        max_length=32,
        choices=TransportReason.choices,
        default=TransportReason.EMERGENCY_ADMISSION,
    )
    admission_reference = models.CharField(max_length=80, blank=True, default="")
    pickup_location = models.CharField(max_length=240)
    destination = models.CharField(max_length=240)
    referring_department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="outbound_patient_transports",
    )
    receiving_department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="inbound_patient_transports",
    )
    receiving_facility = models.CharField(max_length=160, blank=True, default="")
    transport_at = models.DateTimeField(default=timezone.now, db_index=True)
    ambulance = models.ForeignKey(
        AmbulanceVehicle,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="patient_transports",
    )
    transfer_notes = models.TextField(blank=True, default="")
    handover_confirmed = models.BooleanField(default=False)
    handover_confirmed_by_id = models.UUIDField(null=True, blank=True)
    handover_confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "amb_patient_transports"
        ordering = ["-transport_at"]

    def delete(self, *args, **kwargs):
        raise ValidationError("Patient transportation records cannot be hard-deleted.")

    def __str__(self) -> str:
        return f"{self.transport_number} ({self.patient_id})"


class AmbulanceEquipmentAssignment(DecoupledAuditableModel):
    ambulance = models.ForeignKey(
        AmbulanceVehicle, on_delete=models.PROTECT, related_name="equipment_assignments"
    )
    equipment_asset = models.ForeignKey(
        Asset, on_delete=models.PROTECT, related_name="ambulance_equipment_assignments"
    )
    assigned_at = models.DateTimeField(default=timezone.now)
    inspection_status = models.CharField(
        max_length=24,
        choices=EquipmentInspectionStatus.choices,
        default=EquipmentInspectionStatus.OK,
    )
    last_inspected_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "amb_equipment_assignments"
        ordering = ["-assigned_at"]

    def __str__(self) -> str:
        return f"{self.ambulance.ambulance_code} <- {self.equipment_asset.asset_code}"


class FuelExpenseRecord(DecoupledAuditableModel):
    ambulance = models.ForeignKey(
        AmbulanceVehicle, on_delete=models.PROTECT, related_name="fuel_expenses"
    )
    trip = models.ForeignKey(
        AmbulanceTrip,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fuel_expenses",
    )
    expense_type = models.CharField(
        max_length=20,
        choices=ExpenseType.choices,
        default=ExpenseType.FUEL,
        db_index=True,
    )
    expense_date = models.DateField(default=timezone.localdate, db_index=True)
    fuel_liters = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    odometer_reading = models.PositiveIntegerField(null=True, blank=True)
    finance_reference = models.CharField(max_length=80, blank=True, default="")
    remarks = models.TextField(blank=True, default="")
    recorded_by_id = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = "amb_fuel_expenses"
        ordering = ["-expense_date", "-created_at"]

    def __str__(self) -> str:
        return f"{self.ambulance.ambulance_code} - {self.expense_type} ({self.amount})"


class AmbulanceMaintenanceLog(DecoupledAuditableModel):
    ambulance = models.ForeignKey(
        AmbulanceVehicle, on_delete=models.PROTECT, related_name="maintenance_logs"
    )
    work_order = models.ForeignKey(
        MaintenanceWorkOrder,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ambulance_maintenance_logs",
    )
    maintenance_type = models.CharField(
        max_length=20,
        choices=AmbulanceMaintenanceType.choices,
        default=AmbulanceMaintenanceType.PREVENTIVE,
    )
    status = models.CharField(
        max_length=24,
        choices=AmbulanceMaintenanceStatus.choices,
        default=AmbulanceMaintenanceStatus.SCHEDULED,
        db_index=True,
    )
    service_date = models.DateField(default=timezone.localdate)
    next_service_date = models.DateField(null=True, blank=True)
    provider_name = models.CharField(max_length=140, blank=True, default="")
    cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    downtime_hours = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    description = models.TextField(blank=True, default="")
    return_to_service_approved = models.BooleanField(default=False)
    approved_by_id = models.UUIDField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "amb_maintenance_logs"
        ordering = ["-service_date", "-created_at"]

    def __str__(self) -> str:
        return f"{self.ambulance.ambulance_code} - {self.maintenance_type} ({self.status})"
