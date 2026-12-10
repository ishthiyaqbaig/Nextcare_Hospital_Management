from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.views import APIView

from apps.common.audit import record_audit_event
from apps.common.exceptions import NextCareApiError
from apps.common.queries import paginate_queryset
from apps.common.responses import api_success
from apps.iam.models import RolePermission, ScopeType
from apps.iam.permissions import PortalPermission
from apps.iam.services import active_grants_for_user
from apps.opd.models import EncounterStatus
from apps.opd.services import get_authorized_encounter_for_doctor

from .models import BloodRequest


class BloodRequestInput(serializers.Serializer):
    component = serializers.CharField(max_length=120)
    quantity = serializers.IntegerField(min_value=1, max_value=32767)
    indication = serializers.CharField(max_length=4000)
    priority = serializers.ChoiceField(choices=["routine", "urgent"])
    submission_id = serializers.UUIDField()


class BloodRequestOutput(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source="encounter.patient.uhid")
    encounter_number = serializers.CharField(source="encounter.encounter_number")
    clinician = serializers.CharField(source="requested_by.full_name")
    status = serializers.SerializerMethodField()

    def get_status(self, obj) -> str:
        return "pending_review"

    class Meta:
        model = BloodRequest
        fields = (
            "id",
            "patient_uhid",
            "encounter_number",
            "clinician",
            "component",
            "quantity",
            "indication",
            "priority",
            "status",
            "created_at",
        )


class BloodBankView(APIView):
    permission_classes = [PortalPermission]
    audit_module_code = "FR-BBK"
    audit_resource_type = "BloodRequest"

    def get_permission_department_id(self, request):
        grant_id = getattr(request.auth, "active_grant_id", None)
        if grant_id is None or not request.user.is_authenticated:
            return None
        grant = active_grants_for_user(request.user).filter(id=grant_id).first()
        return grant.user_role.department_id if grant else None


def request_rows():
    return BloodRequest.objects.select_related("encounter__patient", "requested_by")


class EncounterBloodRequestsView(BloodBankView):
    allowed_workspaces = ("doctor",)
    allowed_role_codes = ("R-03",)
    permission_map = {
        "GET": [("FR-OPD", "encounter", "view")],
        "POST": [("FR-OPD", "encounter", "update")],
    }

    @extend_schema(responses=BloodRequestOutput(many=True), tags=["Blood Bank"])
    def get(self, request, encounter_id):
        encounter, _ = get_authorized_encounter_for_doctor(
            encounter_id, request=request
        )
        if encounter.patient.hospital_id != encounter.department.hospital_id:
            raise PermissionDenied("Patient and encounter hospital must match.")
        return paginate_queryset(
            request_rows().filter(encounter=encounter), request, BloodRequestOutput
        )

    @extend_schema(
        request=BloodRequestInput,
        responses={201: BloodRequestOutput, 200: BloodRequestOutput},
        tags=["Blood Bank"],
    )
    @transaction.atomic
    def post(self, request, encounter_id):
        serializer = BloodRequestInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        encounter, _ = get_authorized_encounter_for_doctor(
            encounter_id,
            request=request,
            for_update=True,
            required_permissions=(("FR-OPD", "encounter", "update"),),
        )
        if encounter.patient.hospital_id != encounter.department.hospital_id:
            raise PermissionDenied("Patient and encounter hospital must match.")
        key = data.pop("submission_id")
        lookup = {
            "encounter": encounter,
            "requested_by": request.user,
            "submission_id": key,
        }
        existing = BloodRequest.objects.filter(**lookup).first()
        if existing is not None:
            if any(getattr(existing, field) != value for field, value in data.items()):
                raise NextCareApiError(
                    code="IDEMPOTENCY_CONFLICT",
                    message="Submission ID already used.",
                    status_code=409,
                )
            return api_success(BloodRequestOutput(existing).data, request=request)
        if encounter.status != EncounterStatus.IN_PROGRESS:
            raise NextCareApiError(
                code="ENCOUNTER_NOT_ACTIVE",
                message="An in-progress consultation is required.",
                status_code=409,
            )
        row = BloodRequest.objects.create(**lookup, **data)
        record_audit_event(
            request=request,
            action="bbk.request.created",
            module_code="FR-BBK",
            resource_type="BloodRequest",
            resource_id=row.id,
        )
        return api_success(BloodRequestOutput(row).data, request=request, status=201)


class BloodBankQueueView(BloodBankView):
    allowed_workspaces = ("blood-bank",)
    required_permissions = [("FR-BBK", "blood_request", "view")]

    @extend_schema(responses=BloodRequestOutput(many=True), tags=["Blood Bank"])
    def get(self, request):
        user_role = request.active_grant.user_role
        department = user_role.department
        if department is None:
            raise PermissionDenied("A hospital-linked department is required.")
        if not RolePermission.objects.filter(
            role=user_role.role,
            permission__module_code="FR-BBK",
            permission__resource_code="blood_request",
            permission__action="view",
            scope_type=ScopeType.HOSPITAL,
        ).exists():
            raise PermissionDenied("Hospital-scoped blood request review permission is required.")
        rows = request_rows().filter(
            encounter__department__hospital_id=department.hospital_id,
            encounter__patient__hospital_id=department.hospital_id,
        )
        return paginate_queryset(rows, request, BloodRequestOutput)
