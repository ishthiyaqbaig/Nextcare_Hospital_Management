from django.db.models import Q
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.views import APIView

from apps.administration.services import allocate_sequence_number
from apps.common.queries import paginate_queryset, parse_bool_param
from apps.common.responses import api_success
from apps.iam.models import PermissionAction
from apps.iam.permissions import PortalPermission
from apps.iam.services import has_scoped_permission

from .models import (
    AmbulanceCategory,
    AmbulanceComplianceDocument,
    AmbulanceDispatch,
    AmbulanceDriverProfile,
    AmbulanceEquipmentAssignment,
    AmbulanceLocationUpdate,
    AmbulanceMaintenanceLog,
    AmbulanceTrip,
    AmbulanceVehicle,
    EmergencyTransportRequest,
    FuelExpenseRecord,
    PatientTransportRecord,
)
from .serializers import (
    AmbulanceCategorySerializer,
    AmbulanceComplianceDocumentSerializer,
    AmbulanceDispatchSerializer,
    AmbulanceDriverProfileSerializer,
    AmbulanceEquipmentAssignmentSerializer,
    AmbulanceLocationUpdateSerializer,
    AmbulanceMaintenanceLogSerializer,
    AmbulanceTripSerializer,
    AmbulanceVehicleSerializer,
    DispatchCreateSerializer,
    EmergencyRequestCancelSerializer,
    EmergencyTransportRequestSerializer,
    FuelExpenseRecordSerializer,
    PatientTransportRecordSerializer,
    TripTransitionSerializer,
)
from .services import (
    build_ambulance_dashboard_summary,
    cancel_emergency_request,
    complete_maintenance_and_return_to_service,
    confirm_patient_handover,
    create_emergency_request,
    create_maintenance_log,
    dispatch_ambulance,
    export_trips_csv,
    record_location_update,
    register_ambulance,
    transition_trip_status,
)


def _get_or_404(model_or_qs, pk, label: str = "Record"):
    qs = model_or_qs if hasattr(model_or_qs, "filter") else model_or_qs.objects
    obj = qs.filter(pk=pk).first()
    if obj is None:
        raise NotFound(f"{label} not found.")
    return obj


def _require_amb_perm(request, resource: str, action: str) -> None:
    grant = getattr(request, "active_grant", None)
    if not has_scoped_permission(
        user=request.user,
        grant=grant,
        module_code="FR-AMB",
        resource_code=resource,
        action=action,
    ):
        raise PermissionDenied(f"Missing FR-AMB permission: {resource}:{action}.")


class AmbulanceOverviewView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(
        parameters=[
            OpenApiParameter("date_from", OpenApiTypes.DATE),
            OpenApiParameter("date_to", OpenApiTypes.DATE),
        ],
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request):
        _require_amb_perm(request, "dashboard", PermissionAction.VIEW)
        data = build_ambulance_dashboard_summary(
            date_from=request.query_params.get("date_from") or None,
            date_to=request.query_params.get("date_to") or None,
        )
        return api_success(data=data)


class AmbulanceCategoryListCreateView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(responses={200: AmbulanceCategorySerializer(many=True)})
    def get(self, request):
        _require_amb_perm(request, "master_data", PermissionAction.VIEW)
        qs = AmbulanceCategory.objects.all()
        if (active := parse_bool_param(request.query_params.get("is_active"))) is not None:
            qs = qs.filter(is_active=active)
        return paginate_queryset(qs, request, AmbulanceCategorySerializer)

    @extend_schema(request=AmbulanceCategorySerializer, responses={201: AmbulanceCategorySerializer})
    def post(self, request):
        _require_amb_perm(request, "master_data", PermissionAction.CONFIGURE)
        ser = AmbulanceCategorySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save(created_by_id=request.user.id, updated_by_id=request.user.id)
        return api_success(data=AmbulanceCategorySerializer(obj).data, status=status.HTTP_201_CREATED)


class AmbulanceFleetListCreateView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(responses={200: AmbulanceVehicleSerializer(many=True)})
    def get(self, request):
        _require_amb_perm(request, "fleet", PermissionAction.VIEW)
        qs = AmbulanceVehicle.objects.select_related("category", "asset")
        if status_val := request.query_params.get("status"):
            qs = qs.filter(status=status_val)
        if cat_id := request.query_params.get("category"):
            qs = qs.filter(category_id=cat_id)
        if search := request.query_params.get("search"):
            qs = qs.filter(
                Q(ambulance_code__icontains=search)
                | Q(registration_number__icontains=search)
                | Q(make__icontains=search)
                | Q(model_name__icontains=search)
            )
        return paginate_queryset(qs, request, AmbulanceVehicleSerializer)

    @extend_schema(request=AmbulanceVehicleSerializer, responses={201: AmbulanceVehicleSerializer})
    def post(self, request):
        _require_amb_perm(request, "fleet", PermissionAction.CREATE)
        ser = AmbulanceVehicleSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        vehicle = register_ambulance(data=ser.validated_data, user=request.user, request=request)
        return api_success(
            data=AmbulanceVehicleSerializer(vehicle).data, status=status.HTTP_201_CREATED
        )


class AmbulanceFleetDetailView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(responses={200: AmbulanceVehicleSerializer})
    def get(self, request, ambulance_id):
        _require_amb_perm(request, "fleet", PermissionAction.VIEW)
        obj = _get_or_404(
            AmbulanceVehicle.objects.select_related("category", "asset"), ambulance_id, "Ambulance"
        )
        return api_success(data=AmbulanceVehicleSerializer(obj).data)

    @extend_schema(request=AmbulanceVehicleSerializer, responses={200: AmbulanceVehicleSerializer})
    def patch(self, request, ambulance_id):
        _require_amb_perm(request, "fleet", PermissionAction.UPDATE)
        obj = _get_or_404(AmbulanceVehicle, ambulance_id, "Ambulance")
        ser = AmbulanceVehicleSerializer(obj, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save(updated_by_id=request.user.id)
        return api_success(data=ser.data)


class AmbulanceDriverListCreateView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(responses={200: AmbulanceDriverProfileSerializer(many=True)})
    def get(self, request):
        _require_amb_perm(request, "driver", PermissionAction.VIEW)
        qs = AmbulanceDriverProfile.objects.select_related("employee", "assigned_ambulance")
        if duty := request.query_params.get("duty_status"):
            qs = qs.filter(duty_status=duty)
        return paginate_queryset(qs, request, AmbulanceDriverProfileSerializer)

    @extend_schema(
        request=AmbulanceDriverProfileSerializer,
        responses={201: AmbulanceDriverProfileSerializer},
    )
    def post(self, request):
        _require_amb_perm(request, "driver", PermissionAction.CREATE)
        ser = AmbulanceDriverProfileSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save(created_by_id=request.user.id, updated_by_id=request.user.id)
        return api_success(
            data=AmbulanceDriverProfileSerializer(obj).data, status=status.HTTP_201_CREATED
        )


class EmergencyRequestListCreateView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(responses={200: EmergencyTransportRequestSerializer(many=True)})
    def get(self, request):
        _require_amb_perm(request, "request", PermissionAction.VIEW)
        qs = EmergencyTransportRequest.objects.select_related("patient", "required_category")
        if st := request.query_params.get("status"):
            qs = qs.filter(status=st)
        if prio := request.query_params.get("priority"):
            qs = qs.filter(priority=prio)
        return paginate_queryset(qs, request, EmergencyTransportRequestSerializer)

    @extend_schema(
        request=EmergencyTransportRequestSerializer,
        responses={201: EmergencyTransportRequestSerializer},
    )
    def post(self, request):
        _require_amb_perm(request, "request", PermissionAction.CREATE)
        ser = EmergencyTransportRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = create_emergency_request(data=ser.validated_data, user=request.user, request=request)
        return api_success(
            data=EmergencyTransportRequestSerializer(obj).data,
            status=status.HTTP_201_CREATED,
        )


class EmergencyRequestCancelView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(
        request=EmergencyRequestCancelSerializer,
        responses={200: EmergencyTransportRequestSerializer},
    )
    def post(self, request, request_id):
        _require_amb_perm(request, "request", PermissionAction.UPDATE)
        req_obj = _get_or_404(EmergencyTransportRequest, request_id, "Emergency Request")
        ser = EmergencyRequestCancelSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        updated = cancel_emergency_request(
            req=req_obj,
            reason=ser.validated_data["cancellation_reason"],
            user=request.user,
            request=request,
        )
        return api_success(data=EmergencyTransportRequestSerializer(updated).data)


class DispatchListCreateView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(responses={200: AmbulanceDispatchSerializer(many=True)})
    def get(self, request):
        _require_amb_perm(request, "dispatch", PermissionAction.VIEW)
        qs = AmbulanceDispatch.objects.select_related(
            "emergency_request", "ambulance", "driver__employee"
        )
        return paginate_queryset(qs, request, AmbulanceDispatchSerializer)

    @extend_schema(request=DispatchCreateSerializer, responses={201: AmbulanceDispatchSerializer})
    def post(self, request):
        _require_amb_perm(request, "dispatch", PermissionAction.CREATE)
        ser = DispatchCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        v = ser.validated_data
        dispatch = dispatch_ambulance(
            emergency_request_id=v["emergency_request_id"],
            ambulance_id=v["ambulance_id"],
            driver_id=v["driver_id"],
            supporting_staff_ids=v.get("supporting_staff_ids", []),
            notes=v.get("notes", ""),
            start_odometer=v.get("start_odometer"),
            user=request.user,
            request=request,
        )
        return api_success(
            data=AmbulanceDispatchSerializer(dispatch).data, status=status.HTTP_201_CREATED
        )


class TripListView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(responses={200: AmbulanceTripSerializer(many=True)})
    def get(self, request):
        _require_amb_perm(request, "trip", PermissionAction.VIEW)
        qs = AmbulanceTrip.objects.select_related("dispatch", "ambulance", "driver__employee")
        if st := request.query_params.get("status"):
            qs = qs.filter(status=st)
        if amb_id := request.query_params.get("ambulance"):
            qs = qs.filter(ambulance_id=amb_id)
        if drv_id := request.query_params.get("driver"):
            qs = qs.filter(driver_id=drv_id)
        return paginate_queryset(qs, request, AmbulanceTripSerializer)


class TripTransitionView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(request=TripTransitionSerializer, responses={200: AmbulanceTripSerializer})
    def post(self, request, trip_id):
        _require_amb_perm(request, "trip", PermissionAction.UPDATE)
        trip = _get_or_404(AmbulanceTrip, trip_id, "Trip")
        ser = TripTransitionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        v = ser.validated_data
        updated = transition_trip_status(
            trip=trip,
            new_status=v["status"],
            start_odometer=v.get("start_odometer"),
            end_odometer=v.get("end_odometer"),
            reason=v.get("reason", ""),
            remarks=v.get("remarks", ""),
            user=request.user,
            request=request,
        )
        return api_success(data=AmbulanceTripSerializer(updated).data)


class LocationUpdateListCreateView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(responses={200: AmbulanceLocationUpdateSerializer(many=True)})
    def get(self, request):
        _require_amb_perm(request, "location", PermissionAction.VIEW)
        qs = AmbulanceLocationUpdate.objects.select_related("ambulance", "trip")
        if amb_id := request.query_params.get("ambulance"):
            qs = qs.filter(ambulance_id=amb_id)
        return paginate_queryset(qs, request, AmbulanceLocationUpdateSerializer)

    @extend_schema(
        request=AmbulanceLocationUpdateSerializer,
        responses={201: AmbulanceLocationUpdateSerializer},
    )
    def post(self, request):
        _require_amb_perm(request, "location", PermissionAction.CREATE)
        ser = AmbulanceLocationUpdateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        v = ser.validated_data
        upd = record_location_update(
            ambulance=v["ambulance"],
            trip=v.get("trip"),
            location_label=v["location_label"],
            latitude=v.get("latitude"),
            longitude=v.get("longitude"),
            notes=v.get("notes", ""),
            user=request.user,
            request=request,
        )
        return api_success(
            data=AmbulanceLocationUpdateSerializer(upd).data, status=status.HTTP_201_CREATED
        )


class PatientTransportListCreateView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(responses={200: PatientTransportRecordSerializer(many=True)})
    def get(self, request):
        _require_amb_perm(request, "transport", PermissionAction.VIEW)
        qs = PatientTransportRecord.objects.select_related("patient", "ambulance")
        return paginate_queryset(qs, request, PatientTransportRecordSerializer)

    @extend_schema(
        request=PatientTransportRecordSerializer,
        responses={201: PatientTransportRecordSerializer},
    )
    def post(self, request):
        _require_amb_perm(request, "transport", PermissionAction.CREATE)
        ser = PatientTransportRecordSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save(
            transport_number=allocate_sequence_number("AMB-TRN")[0],
            created_by_id=request.user.id,
            updated_by_id=request.user.id,
        )
        return api_success(
            data=PatientTransportRecordSerializer(obj).data, status=status.HTTP_201_CREATED
        )


class PatientTransportHandoverView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(request=None, responses={200: PatientTransportRecordSerializer})
    def post(self, request, transport_id):
        _require_amb_perm(request, "transport", PermissionAction.UPDATE)
        department = getattr(request.active_grant.user_role, "department", None)
        if department is None or department.hospital_id is None:
            raise PermissionDenied("Hospital-scoped ambulance transport grant is required.")
        record = PatientTransportRecord.objects.filter(
            id=transport_id, patient__hospital_id=department.hospital_id
        ).first()
        if record is None:
            raise NotFound("Patient transport record not found.")
        updated = confirm_patient_handover(
            transport_id=record.id, user=request.user, request=request
        )
        return api_success(data=PatientTransportRecordSerializer(updated).data, request=request)


class EquipmentAssignmentListCreateView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(responses={200: AmbulanceEquipmentAssignmentSerializer(many=True)})
    def get(self, request):
        _require_amb_perm(request, "equipment", PermissionAction.VIEW)
        qs = AmbulanceEquipmentAssignment.objects.select_related("ambulance", "equipment_asset")
        return paginate_queryset(qs, request, AmbulanceEquipmentAssignmentSerializer)

    @extend_schema(
        request=AmbulanceEquipmentAssignmentSerializer,
        responses={201: AmbulanceEquipmentAssignmentSerializer},
    )
    def post(self, request):
        _require_amb_perm(request, "equipment", PermissionAction.CREATE)
        ser = AmbulanceEquipmentAssignmentSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save(created_by_id=request.user.id, updated_by_id=request.user.id)
        return api_success(
            data=AmbulanceEquipmentAssignmentSerializer(obj).data,
            status=status.HTTP_201_CREATED,
        )


class FuelExpenseListCreateView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(responses={200: FuelExpenseRecordSerializer(many=True)})
    def get(self, request):
        _require_amb_perm(request, "expense", PermissionAction.VIEW)
        qs = FuelExpenseRecord.objects.select_related("ambulance", "trip")
        return paginate_queryset(qs, request, FuelExpenseRecordSerializer)

    @extend_schema(request=FuelExpenseRecordSerializer, responses={201: FuelExpenseRecordSerializer})
    def post(self, request):
        _require_amb_perm(request, "expense", PermissionAction.CREATE)
        ser = FuelExpenseRecordSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save(
            recorded_by_id=request.user.id,
            created_by_id=request.user.id,
            updated_by_id=request.user.id,
        )
        return api_success(
            data=FuelExpenseRecordSerializer(obj).data, status=status.HTTP_201_CREATED
        )


class MaintenanceLogListCreateView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(responses={200: AmbulanceMaintenanceLogSerializer(many=True)})
    def get(self, request):
        _require_amb_perm(request, "maintenance", PermissionAction.VIEW)
        qs = AmbulanceMaintenanceLog.objects.select_related("ambulance", "work_order")
        return paginate_queryset(qs, request, AmbulanceMaintenanceLogSerializer)

    @extend_schema(
        request=AmbulanceMaintenanceLogSerializer,
        responses={201: AmbulanceMaintenanceLogSerializer},
    )
    def post(self, request):
        _require_amb_perm(request, "maintenance", PermissionAction.CREATE)
        ser = AmbulanceMaintenanceLogSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        log = create_maintenance_log(data=ser.validated_data, user=request.user, request=request)
        return api_success(
            data=AmbulanceMaintenanceLogSerializer(log).data, status=status.HTTP_201_CREATED
        )


class MaintenanceReturnToServiceView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(request=None, responses={200: AmbulanceMaintenanceLogSerializer})
    def post(self, request, log_id):
        _require_amb_perm(request, "maintenance", PermissionAction.APPROVE)
        log = _get_or_404(AmbulanceMaintenanceLog, log_id, "Maintenance Log")
        updated = complete_maintenance_and_return_to_service(
            log=log, user=request.user, request=request
        )
        return api_success(data=AmbulanceMaintenanceLogSerializer(updated).data)


class ComplianceDocumentListCreateView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(responses={200: AmbulanceComplianceDocumentSerializer(many=True)})
    def get(self, request):
        _require_amb_perm(request, "compliance", PermissionAction.VIEW)
        qs = AmbulanceComplianceDocument.objects.select_related("ambulance")
        return paginate_queryset(qs, request, AmbulanceComplianceDocumentSerializer)

    @extend_schema(
        request=AmbulanceComplianceDocumentSerializer,
        responses={201: AmbulanceComplianceDocumentSerializer},
    )
    def post(self, request):
        _require_amb_perm(request, "compliance", PermissionAction.CREATE)
        ser = AmbulanceComplianceDocumentSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save(created_by_id=request.user.id, updated_by_id=request.user.id)
        return api_success(
            data=AmbulanceComplianceDocumentSerializer(obj).data,
            status=status.HTTP_201_CREATED,
        )


class TripsCsvExportView(APIView):
    permission_classes = [PortalPermission]

    @extend_schema(responses={200: OpenApiTypes.STR})
    def get(self, request):
        _require_amb_perm(request, "report", PermissionAction.VIEW)
        content = export_trips_csv()
        resp = HttpResponse(content, content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="ambulance-trips.csv"'
        return resp
