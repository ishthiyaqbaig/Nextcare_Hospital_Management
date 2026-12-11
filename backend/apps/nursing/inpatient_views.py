from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.views import APIView

from apps.common.queries import paginate_queryset
from apps.common.responses import api_success
from apps.iam.models import PermissionAction

from .inpatient_serializers import (
    InpatientNursingAssessmentCreateSerializer,
    InpatientNursingAssessmentSerializer,
    IntakeOutputCreateSerializer,
    IntakeOutputRecordSerializer,
    MarAdministerSerializer,
    MarExceptionSerializer,
    MarScheduleCreateSerializer,
    MedicationAdministrationRecordSerializer,
    NursingCarePlanCreateSerializer,
    NursingCarePlanSerializer,
    NursingCarePlanStatusSerializer,
    NursingCareTaskCreateSerializer,
    NursingCareTaskSerializer,
    NursingCareTaskUpdateSerializer,
    SeniorApprovalCreateSerializer,
    SeniorApprovalDecisionSerializer,
    SeniorNursingApprovalSerializer,
    ShiftHandoverAcknowledgeSerializer,
    ShiftHandoverCreateSerializer,
    ShiftHandoverSerializer,
)
from .inpatient_services import (
    acknowledge_shift_handover,
    add_care_task,
    administer_mar_dose,
    create_care_plan,
    create_senior_approval_request,
    create_shift_handover,
    decide_senior_approval,
    list_care_plans,
    list_inpatient_assessments,
    list_intake_output_with_balance,
    list_mar_entries,
    list_senior_approvals,
    list_shift_handovers,
    record_inpatient_assessment,
    record_intake_output,
    record_mar_exception,
    schedule_mar_dose,
    update_care_plan_status,
    update_care_task,
)
from .permissions import NursingPortalPermission

INPATIENT_NURSING_WORKSPACES = ("nursing", "ipd", "icu", "doctor", "administration")
INPATIENT_NURSING_READ_WORKSPACES = (
    "nursing",
    "ipd",
    "icu",
    "doctor",
    "administration",
    "management",
)


class InpatientNursingAssessmentCollectionView(APIView):
    """Inpatient ward & ICU nursing assessments (`GET,POST /api/v1/nursing/inpatient/assessments/`)."""

    permission_classes = [NursingPortalPermission]
    permission_map = {
        "GET": [("FR-NUR", "assessment", PermissionAction.VIEW)],
        "POST": [("FR-NUR", "assessment", PermissionAction.CREATE)],
    }
    allowed_workspaces_map = {
        "GET": INPATIENT_NURSING_READ_WORKSPACES,
        "POST": ("nursing", "ipd", "icu"),
    }
    allowed_role_codes_map = {
        "GET": ("R-01", "R-02", "R-03", "R-04"),
        "POST": ("R-04",),
    }

    @extend_schema(
        summary="List inpatient ward/ICU nursing assessments (FR-NUR)",
        parameters=[OpenApiParameter(name="admission_id", required=False, type=str)],
        responses={200: InpatientNursingAssessmentSerializer(many=True), 401: dict, 403: dict},
        tags=["Nursing"],
    )
    def get(self, request):
        qs = list_inpatient_assessments(
            request, admission_id=request.query_params.get("admission_id")
        )
        page = paginate_queryset(request, qs)
        return api_success(
            InpatientNursingAssessmentSerializer(page.items, many=True).data,
            request=request,
            pagination=page.pagination,
            links=page.links,
        )

    @extend_schema(
        summary="Record inpatient ward/ICU nursing vitals & observations (FR-NUR)",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                location=OpenApiParameter.HEADER,
                required=True,
                type=str,
            )
        ],
        request=InpatientNursingAssessmentCreateSerializer,
        responses={
            200: InpatientNursingAssessmentSerializer,
            201: InpatientNursingAssessmentSerializer,
            400: dict,
            401: dict,
            403: dict,
            404: dict,
            409: dict,
        },
        tags=["Nursing"],
    )
    def post(self, request):
        ser = InpatientNursingAssessmentCreateSerializer(data=request.data or {})
        ser.is_valid(raise_exception=True)
        code, body = record_inpatient_assessment(
            request,
            ser.validated_data,
            raw_idempotency_key=request.headers.get("Idempotency-Key"),
        )
        return api_success(body, request=request, status=code)


class NursingCarePlanCollectionView(APIView):
    """Ward & ICU nursing care plans (`GET,POST /api/v1/nursing/care-plans/`)."""

    permission_classes = [NursingPortalPermission]
    permission_map = {
        "GET": [("FR-NUR", "care_plan", PermissionAction.VIEW)],
        "POST": [("FR-NUR", "care_plan", PermissionAction.CREATE)],
    }
    allowed_workspaces_map = {
        "GET": INPATIENT_NURSING_READ_WORKSPACES,
        "POST": INPATIENT_NURSING_WORKSPACES,
    }
    allowed_role_codes_map = {
        "GET": ("R-01", "R-02", "R-03", "R-04"),
        "POST": ("R-01", "R-03", "R-04"),
    }

    @extend_schema(
        summary="List nursing care plans and assigned interventions",
        parameters=[OpenApiParameter(name="admission_id", required=False, type=str)],
        responses={200: NursingCarePlanSerializer(many=True), 401: dict, 403: dict},
        tags=["Nursing"],
    )
    def get(self, request):
        qs = list_care_plans(request, admission_id=request.query_params.get("admission_id"))
        page = paginate_queryset(request, qs)
        return api_success(
            NursingCarePlanSerializer(page.items, many=True).data,
            request=request,
            pagination=page.pagination,
            links=page.links,
        )

    @extend_schema(
        summary="Create nursing care plan with tasks",
        request=NursingCarePlanCreateSerializer,
        responses={201: NursingCarePlanSerializer, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Nursing"],
    )
    def post(self, request):
        ser = NursingCarePlanCreateSerializer(data=request.data or {})
        ser.is_valid(raise_exception=True)
        cp = create_care_plan(request, ser.validated_data)
        return api_success(NursingCarePlanSerializer(cp).data, request=request, status=201)


class NursingCarePlanStatusView(APIView):
    """Update nursing care plan lifecycle status."""

    permission_classes = [NursingPortalPermission]
    permission_map = {"PATCH": [("FR-NUR", "care_plan", PermissionAction.UPDATE)]}
    allowed_workspaces = INPATIENT_NURSING_WORKSPACES
    allowed_role_codes = ("R-01", "R-03", "R-04")

    @extend_schema(
        summary="Update nursing care plan status",
        request=NursingCarePlanStatusSerializer,
        responses={200: NursingCarePlanSerializer, 400: dict, 401: dict, 403: dict, 404: dict},
        tags=["Nursing"],
    )
    def patch(self, request, care_plan_id: str):
        ser = NursingCarePlanStatusSerializer(data=request.data or {})
        ser.is_valid(raise_exception=True)
        cp = update_care_plan_status(request, care_plan_id, ser.validated_data)
        return api_success(NursingCarePlanSerializer(cp).data, request=request)


class NursingCarePlanTaskCreateView(APIView):
    """Add an intervention task to an existing nursing care plan."""

    permission_classes = [NursingPortalPermission]
    permission_map = {"POST": [("FR-NUR", "care_plan", PermissionAction.UPDATE)]}
    allowed_workspaces = INPATIENT_NURSING_WORKSPACES
    allowed_role_codes = ("R-01", "R-03", "R-04")

    @extend_schema(
        summary="Add intervention task to nursing care plan",
        request=NursingCareTaskCreateSerializer,
        responses={201: NursingCareTaskSerializer, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Nursing"],
    )
    def post(self, request, care_plan_id: str):
        ser = NursingCareTaskCreateSerializer(data=request.data or {})
        ser.is_valid(raise_exception=True)
        task = add_care_task(request, care_plan_id, ser.validated_data)
        return api_success(NursingCareTaskSerializer(task).data, request=request, status=201)


class NursingCareTaskDetailView(APIView):
    """Update intervention task execution status."""

    permission_classes = [NursingPortalPermission]
    permission_map = {"PATCH": [("FR-NUR", "care_plan", PermissionAction.UPDATE)]}
    allowed_workspaces = INPATIENT_NURSING_WORKSPACES
    allowed_role_codes = ("R-01", "R-03", "R-04")

    @extend_schema(
        summary="Complete or skip nursing care task",
        request=NursingCareTaskUpdateSerializer,
        responses={200: NursingCareTaskSerializer, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Nursing"],
    )
    def patch(self, request, task_id: str):
        ser = NursingCareTaskUpdateSerializer(data=request.data or {})
        ser.is_valid(raise_exception=True)
        task = update_care_task(request, task_id, ser.validated_data)
        return api_success(NursingCareTaskSerializer(task).data, request=request)


class MarCollectionView(APIView):
    """List or schedule inpatient MAR doses linked to finalized prescriptions."""

    permission_classes = [NursingPortalPermission]
    permission_map = {
        "GET": [("FR-NUR", "mar", PermissionAction.VIEW)],
        "POST": [("FR-NUR", "mar", PermissionAction.CREATE)],
    }
    allowed_workspaces_map = {
        "GET": INPATIENT_NURSING_READ_WORKSPACES,
        "POST": INPATIENT_NURSING_WORKSPACES,
    }
    allowed_role_codes_map = {
        "GET": ("R-01", "R-02", "R-03", "R-04"),
        "POST": ("R-01", "R-03", "R-04"),
    }

    @extend_schema(
        summary="List inpatient MAR entries",
        parameters=[OpenApiParameter(name="admission_id", required=False, type=str)],
        responses={200: MedicationAdministrationRecordSerializer(many=True), 401: dict, 403: dict},
        tags=["Nursing"],
    )
    def get(self, request):
        qs = list_mar_entries(request, admission_id=request.query_params.get("admission_id"))
        page = paginate_queryset(request, qs)
        return api_success(
            MedicationAdministrationRecordSerializer(page.items, many=True).data,
            request=request,
            pagination=page.pagination,
            links=page.links,
        )

    @extend_schema(
        summary="Schedule MAR dose from finalized FR-RX prescription",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                location=OpenApiParameter.HEADER,
                required=True,
                type=str,
            )
        ],
        request=MarScheduleCreateSerializer,
        responses={
            200: MedicationAdministrationRecordSerializer,
            201: MedicationAdministrationRecordSerializer,
            400: dict,
            401: dict,
            403: dict,
            404: dict,
            409: dict,
        },
        tags=["Nursing"],
    )
    def post(self, request):
        ser = MarScheduleCreateSerializer(data=request.data or {})
        ser.is_valid(raise_exception=True)
        code, body = schedule_mar_dose(
            request,
            ser.validated_data,
            raw_idempotency_key=request.headers.get("Idempotency-Key"),
        )
        return api_success(body, request=request, status=code)


class MarAdministerView(APIView):
    """Atomically administer a scheduled MAR dose with allergy & concurrency protection."""

    permission_classes = [NursingPortalPermission]
    permission_map = {"POST": [("FR-NUR", "mar", PermissionAction.ADMINISTER)]}
    allowed_workspaces = ("nursing", "ipd", "icu", "doctor")
    allowed_role_codes = ("R-03", "R-04")

    @extend_schema(
        summary="Administer MAR dose (blocks duplicate doses & unchecked allergy conflicts)",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                location=OpenApiParameter.HEADER,
                required=True,
                type=str,
            )
        ],
        request=MarAdministerSerializer,
        responses={
            200: MedicationAdministrationRecordSerializer,
            400: dict,
            401: dict,
            403: dict,
            404: dict,
            409: dict,
        },
        tags=["Nursing"],
    )
    def post(self, request, mar_id: str):
        ser = MarAdministerSerializer(data=request.data or {})
        ser.is_valid(raise_exception=True)
        code, body = administer_mar_dose(
            request,
            mar_id,
            ser.validated_data,
            raw_idempotency_key=request.headers.get("Idempotency-Key"),
        )
        return api_success(body, request=request, status=code)


class MarExceptionView(APIView):
    """Record missed, refused, or held MAR dose with optional senior escalation."""

    permission_classes = [NursingPortalPermission]
    permission_map = {"POST": [("FR-NUR", "mar", PermissionAction.ADMINISTER)]}
    allowed_workspaces = ("nursing", "ipd", "icu", "doctor")
    allowed_role_codes = ("R-03", "R-04")

    @extend_schema(
        summary="Record missed, refused, or held MAR exception and escalate",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                location=OpenApiParameter.HEADER,
                required=True,
                type=str,
            )
        ],
        request=MarExceptionSerializer,
        responses={
            200: MedicationAdministrationRecordSerializer,
            400: dict,
            401: dict,
            403: dict,
            404: dict,
            409: dict,
        },
        tags=["Nursing"],
    )
    def post(self, request, mar_id: str):
        ser = MarExceptionSerializer(data=request.data or {})
        ser.is_valid(raise_exception=True)
        code, body = record_mar_exception(
            request,
            mar_id,
            ser.validated_data,
            raw_idempotency_key=request.headers.get("Idempotency-Key"),
        )
        return api_success(body, request=request, status=code)


class IntakeOutputView(APIView):
    """Fluid intake/output records & balance summary (`GET,POST /api/v1/nursing/intake-output/`)."""

    permission_classes = [NursingPortalPermission]
    permission_map = {
        "GET": [("FR-NUR", "intake_output", PermissionAction.VIEW)],
        "POST": [("FR-NUR", "intake_output", PermissionAction.CREATE)],
    }
    allowed_workspaces_map = {
        "GET": INPATIENT_NURSING_READ_WORKSPACES,
        "POST": ("nursing", "ipd", "icu", "doctor"),
    }
    allowed_role_codes_map = {
        "GET": ("R-01", "R-02", "R-03", "R-04"),
        "POST": ("R-03", "R-04"),
    }

    @extend_schema(
        summary="Get inpatient fluid intake/output records and net balance",
        parameters=[OpenApiParameter(name="admission_id", required=True, type=str)],
        responses={200: dict, 400: dict, 401: dict, 403: dict, 404: dict},
        tags=["Nursing"],
    )
    def get(self, request):
        adm_id = request.query_params.get("admission_id") or ""
        return api_success(
            list_intake_output_with_balance(request, admission_id_raw=adm_id),
            request=request,
        )

    @extend_schema(
        summary="Record inpatient fluid intake or output measurement",
        request=IntakeOutputCreateSerializer,
        responses={201: IntakeOutputRecordSerializer, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Nursing"],
    )
    def post(self, request):
        ser = IntakeOutputCreateSerializer(data=request.data or {})
        ser.is_valid(raise_exception=True)
        rec = record_intake_output(request, ser.validated_data)
        return api_success(IntakeOutputRecordSerializer(rec).data, request=request, status=201)


class ShiftHandoverCollectionView(APIView):
    """List or submit ward/ICU shift handovers."""

    permission_classes = [NursingPortalPermission]
    permission_map = {
        "GET": [("FR-NUR", "handover", PermissionAction.VIEW)],
        "POST": [("FR-NUR", "handover", PermissionAction.CREATE)],
    }
    allowed_workspaces_map = {
        "GET": INPATIENT_NURSING_READ_WORKSPACES,
        "POST": ("nursing", "ipd", "icu"),
    }
    allowed_role_codes_map = {
        "GET": ("R-01", "R-02", "R-03", "R-04"),
        "POST": ("R-04",),
    }

    @extend_schema(
        summary="List shift handovers",
        parameters=[OpenApiParameter(name="admission_id", required=False, type=str)],
        responses={200: ShiftHandoverSerializer(many=True), 401: dict, 403: dict},
        tags=["Nursing"],
    )
    def get(self, request):
        qs = list_shift_handovers(request, admission_id=request.query_params.get("admission_id"))
        page = paginate_queryset(request, qs)
        return api_success(
            ShiftHandoverSerializer(page.items, many=True).data,
            request=request,
            pagination=page.pagination,
            links=page.links,
        )

    @extend_schema(
        summary="Submit shift handover with live pending-task & clinical alert snapshot",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                location=OpenApiParameter.HEADER,
                required=True,
                type=str,
            )
        ],
        request=ShiftHandoverCreateSerializer,
        responses={200: ShiftHandoverSerializer, 201: ShiftHandoverSerializer, 400: dict, 401: dict, 403: dict, 404: dict},
        tags=["Nursing"],
    )
    def post(self, request):
        ser = ShiftHandoverCreateSerializer(data=request.data or {})
        ser.is_valid(raise_exception=True)
        code, body = create_shift_handover(
            request,
            ser.validated_data,
            raw_idempotency_key=request.headers.get("Idempotency-Key"),
        )
        return api_success(body, request=request, status=code)


class ShiftHandoverAcknowledgeView(APIView):
    """Acknowledge incoming shift handover (outgoing nurse blocked from self-acknowledging)."""

    permission_classes = [NursingPortalPermission]
    permission_map = {"POST": [("FR-NUR", "handover", PermissionAction.UPDATE)]}
    allowed_workspaces = ("nursing", "ipd", "icu")
    allowed_role_codes = ("R-04",)

    @extend_schema(
        summary="Acknowledge shift handover by incoming nurse",
        request=ShiftHandoverAcknowledgeSerializer,
        responses={200: ShiftHandoverSerializer, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Nursing"],
    )
    def post(self, request, handover_id: str):
        ser = ShiftHandoverAcknowledgeSerializer(data=request.data or {})
        ser.is_valid(raise_exception=True)
        sh = acknowledge_shift_handover(request, handover_id, ser.validated_data)
        return api_success(ShiftHandoverSerializer(sh).data, request=request)


class SeniorApprovalCollectionView(APIView):
    """List or create senior nurse review / escalation requests."""

    permission_classes = [NursingPortalPermission]
    permission_map = {
        "GET": [("FR-NUR", "assessment", PermissionAction.VIEW)],
        "POST": [
            ("FR-NUR", "assessment", PermissionAction.CREATE),
            ("FR-NUR", "care_plan", PermissionAction.CREATE),
            ("FR-NUR", "mar", PermissionAction.CREATE),
        ],
    }
    allowed_workspaces_map = {
        "GET": INPATIENT_NURSING_READ_WORKSPACES,
        "POST": ("nursing", "ipd", "icu", "doctor"),
    }
    allowed_role_codes_map = {
        "GET": ("R-01", "R-02", "R-03", "R-04"),
        "POST": ("R-03", "R-04"),
    }

    @extend_schema(
        summary="List senior nursing review & escalation requests",
        parameters=[OpenApiParameter(name="status", required=False, type=str)],
        responses={200: SeniorNursingApprovalSerializer(many=True), 401: dict, 403: dict},
        tags=["Nursing"],
    )
    def get(self, request):
        qs = list_senior_approvals(request, status_filter=request.query_params.get("status"))
        page = paginate_queryset(request, qs)
        return api_success(
            SeniorNursingApprovalSerializer(page.items, many=True).data,
            request=request,
            pagination=page.pagination,
            links=page.links,
        )

    @extend_schema(
        summary="Request senior nurse review / clinical escalation",
        request=SeniorApprovalCreateSerializer,
        responses={201: SeniorNursingApprovalSerializer, 400: dict, 401: dict, 403: dict, 404: dict},
        tags=["Nursing"],
    )
    def post(self, request):
        ser = SeniorApprovalCreateSerializer(data=request.data or {})
        ser.is_valid(raise_exception=True)
        sa = create_senior_approval_request(request, ser.validated_data)
        return api_success(SeniorNursingApprovalSerializer(sa).data, request=request, status=201)


class SeniorApprovalDecisionView(APIView):
    """Approve or reject senior nursing review requests (four-eyes separation enforced)."""

    permission_classes = [NursingPortalPermission]
    permission_map = {
        "POST": [
            ("FR-NUR", "senior_approval", PermissionAction.APPROVE),
            ("FR-NUR", "senior_approval", PermissionAction.REJECT),
        ],
    }
    allowed_workspaces = ("nursing", "ipd", "icu", "doctor", "administration")
    allowed_role_codes = ("R-01", "R-03", "R-04")

    @extend_schema(
        summary="Approve or reject senior nursing review / escalation (no self-approval)",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                location=OpenApiParameter.HEADER,
                required=True,
                type=str,
            )
        ],
        request=SeniorApprovalDecisionSerializer,
        responses={
            200: SeniorNursingApprovalSerializer,
            400: dict,
            401: dict,
            403: dict,
            404: dict,
            409: dict,
        },
        tags=["Nursing"],
    )
    def post(self, request, approval_id: str):
        ser = SeniorApprovalDecisionSerializer(data=request.data or {})
        ser.is_valid(raise_exception=True)
        code, body = decide_senior_approval(
            request,
            approval_id,
            ser.validated_data,
            raw_idempotency_key=request.headers.get("Idempotency-Key"),
        )
        return api_success(body, request=request, status=code)
