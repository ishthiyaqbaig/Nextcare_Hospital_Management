from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.views import APIView

from apps.common.queries import paginate_queryset
from apps.iam.models import PermissionAction
from apps.iam.permissions import PortalPermission

from .models import PrescriptionStatus
from .serializers import PrescriptionSerializer
from .services import list_prescriptions_queryset


class PharmacyQueueView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ("pharmacy",)
    allowed_role_codes = ("R-06",)
    required_permissions = [("FR-RX", "prescription", PermissionAction.VIEW)]
    audit_module_code = "FR-PHM"
    audit_resource_type = "Prescription"

    @extend_schema(
        summary="List finalized prescriptions for pharmacy review",
        parameters=[OpenApiParameter("search", str)],
        responses={200: PrescriptionSerializer(many=True), 403: dict},
        tags=["Pharmacy"],
    )
    def get(self, request):
        queryset = list_prescriptions_queryset(request).filter(
            Q(valid_until__isnull=True) | Q(valid_until__gte=timezone.localdate()),
            status=PrescriptionStatus.FINALIZED,
            finalized_at__isnull=False,
        )
        return paginate_queryset(queryset, request, PrescriptionSerializer)
