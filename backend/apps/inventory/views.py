from uuid import UUID

from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.views import APIView

from apps.common.queries import (
    paginate_queryset,
    parse_bool_param,
    parse_ordering_param,
)
from apps.common.responses import api_success
from apps.iam.models import PermissionAction
from apps.iam.permissions import PortalPermission

from .models import InventoryItem, StockBatch, StockBatchStatus, Store
from .serializers import (
    InventoryItemCreateSerializer,
    InventoryItemPatchSerializer,
    InventoryItemSerializer,
    StockBatchSerializer,
    StoreCreateSerializer,
    StorePatchSerializer,
    StoreSerializer,
)
from .services import (
    create_inventory_item,
    create_store,
    update_inventory_item,
    update_store,
)


def _uuid_filter(request, name: str):
    raw = request.query_params.get(name)
    if raw in (None, ""):
        return None
    try:
        return UUID(raw)
    except (TypeError, ValueError) as exc:
        raise ValidationError({name: "Must be a valid UUID."}) from exc


class StoreListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ("supply-chain",)
    permission_map = {
        "GET": [("FR-INV", "stores", PermissionAction.VIEW)],
        "POST": [("FR-INV", "master_data", PermissionAction.CONFIGURE)],
    }
    allowed_role_codes = ("R-01", "R-13", "R-16")
    audit_module_code = "FR-INV"
    audit_resource_type = "Store"

    @extend_schema(
        operation_id="api_v1_inventory_stores_list",
        summary="List inventory stores",
        parameters=[
            OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY),
            OpenApiParameter("page_size", OpenApiTypes.INT, OpenApiParameter.QUERY),
            OpenApiParameter("search", OpenApiTypes.STR, OpenApiParameter.QUERY),
            OpenApiParameter("active_only", OpenApiTypes.BOOL, OpenApiParameter.QUERY),
            OpenApiParameter("ordering", OpenApiTypes.STR, OpenApiParameter.QUERY),
        ],
        responses={200: StoreSerializer(many=True), 400: dict, 401: dict, 403: dict},
        tags=["Inventory"],
    )
    def get(self, request):
        queryset = Store.objects.all()
        search = (request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(store_code__icontains=search)
                | Q(name__icontains=search)
                | Q(location_description__icontains=search)
            )
        active_only = parse_bool_param(request, "active_only")
        if active_only is not None:
            queryset = queryset.filter(is_active=active_only)
        ordering = parse_ordering_param(
            request, allowed=("store_code", "-store_code", "name", "-name"), default="store_code"
        )
        return paginate_queryset(queryset.order_by(ordering), request, StoreSerializer)

    @extend_schema(
        operation_id="api_v1_inventory_stores_create",
        summary="Create an inventory store",
        request=StoreCreateSerializer,
        responses={201: StoreSerializer, 400: dict, 401: dict, 403: dict},
        tags=["Inventory"],
    )
    def post(self, request):
        serializer = StoreCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        store = create_store(request=request, data=dict(serializer.validated_data))
        return api_success(StoreSerializer(store).data, request=request, status=status.HTTP_201_CREATED)


class StoreDetailView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ("supply-chain",)
    permission_map = {
        "GET": [("FR-INV", "stores", PermissionAction.VIEW)],
        "PATCH": [("FR-INV", "master_data", PermissionAction.CONFIGURE)],
    }
    allowed_role_codes = ("R-01", "R-13", "R-16")
    audit_module_code = "FR-INV"
    audit_resource_type = "Store"

    @extend_schema(
        operation_id="api_v1_inventory_stores_retrieve",
        summary="Retrieve an inventory store",
        responses={200: StoreSerializer, 401: dict, 403: dict, 404: dict},
        tags=["Inventory"],
    )
    def get(self, request, store_id):
        store = get_object_or_404(Store, id=store_id)
        return api_success(StoreSerializer(store).data, request=request)

    @extend_schema(
        operation_id="api_v1_inventory_stores_partial_update",
        summary="Update inventory store fields",
        request=StorePatchSerializer,
        responses={200: StoreSerializer, 400: dict, 401: dict, 403: dict, 404: dict},
        tags=["Inventory"],
    )
    def patch(self, request, store_id):
        store = get_object_or_404(Store, id=store_id)
        serializer = StorePatchSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        store = update_store(request=request, store=store, data=dict(serializer.validated_data))
        return api_success(StoreSerializer(store).data, request=request)


class InventoryItemListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ("supply-chain",)
    permission_map = {
        "GET": [("FR-INV", "items", PermissionAction.VIEW)],
        "POST": [("FR-INV", "master_data", PermissionAction.CONFIGURE)],
    }
    allowed_role_codes = ("R-01", "R-13", "R-16")
    audit_module_code = "FR-INV"
    audit_resource_type = "InventoryItem"

    @extend_schema(
        operation_id="api_v1_inventory_items_list",
        summary="List inventory items",
        parameters=[
            OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY),
            OpenApiParameter("page_size", OpenApiTypes.INT, OpenApiParameter.QUERY),
            OpenApiParameter("search", OpenApiTypes.STR, OpenApiParameter.QUERY),
            OpenApiParameter("active_only", OpenApiTypes.BOOL, OpenApiParameter.QUERY),
            OpenApiParameter("ordering", OpenApiTypes.STR, OpenApiParameter.QUERY),
        ],
        responses={200: InventoryItemSerializer(many=True), 400: dict, 401: dict, 403: dict},
        tags=["Inventory"],
    )
    def get(self, request):
        queryset = InventoryItem.objects.all()
        search = (request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(item_code__icontains=search)
                | Q(item_name__icontains=search)
                | Q(category__icontains=search)
            )
        active_only = parse_bool_param(request, "active_only")
        if active_only is not None:
            queryset = queryset.filter(is_active=active_only)
        ordering = parse_ordering_param(
            request,
            allowed=("item_code", "-item_code", "item_name", "-item_name"),
            default="item_code",
        )
        return paginate_queryset(queryset.order_by(ordering), request, InventoryItemSerializer)

    @extend_schema(
        operation_id="api_v1_inventory_items_create",
        summary="Create an inventory item",
        request=InventoryItemCreateSerializer,
        responses={201: InventoryItemSerializer, 400: dict, 401: dict, 403: dict},
        tags=["Inventory"],
    )
    def post(self, request):
        serializer = InventoryItemCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = create_inventory_item(request=request, data=dict(serializer.validated_data))
        return api_success(
            InventoryItemSerializer(item).data, request=request, status=status.HTTP_201_CREATED
        )


class InventoryItemDetailView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ("supply-chain",)
    permission_map = {
        "GET": [("FR-INV", "items", PermissionAction.VIEW)],
        "PATCH": [("FR-INV", "master_data", PermissionAction.CONFIGURE)],
    }
    allowed_role_codes = ("R-01", "R-13", "R-16")
    audit_module_code = "FR-INV"
    audit_resource_type = "InventoryItem"

    @extend_schema(
        operation_id="api_v1_inventory_items_retrieve",
        summary="Retrieve an inventory item",
        responses={200: InventoryItemSerializer, 401: dict, 403: dict, 404: dict},
        tags=["Inventory"],
    )
    def get(self, request, item_id):
        item = get_object_or_404(InventoryItem, id=item_id)
        return api_success(InventoryItemSerializer(item).data, request=request)

    @extend_schema(
        operation_id="api_v1_inventory_items_partial_update",
        summary="Update inventory item fields",
        request=InventoryItemPatchSerializer,
        responses={200: InventoryItemSerializer, 400: dict, 401: dict, 403: dict, 404: dict},
        tags=["Inventory"],
    )
    def patch(self, request, item_id):
        item = get_object_or_404(InventoryItem, id=item_id)
        serializer = InventoryItemPatchSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        item = update_inventory_item(request=request, item=item, data=dict(serializer.validated_data))
        return api_success(InventoryItemSerializer(item).data, request=request)


class StockBatchListView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ("supply-chain",)
    required_permissions = [("FR-INV", "batches", PermissionAction.VIEW)]
    allowed_role_codes = ("R-01", "R-13", "R-16")
    audit_module_code = "FR-INV"
    audit_resource_type = "StockBatch"

    @extend_schema(
        operation_id="api_v1_inventory_batches_list",
        summary="List recorded stock batches",
        parameters=[
            OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY),
            OpenApiParameter("page_size", OpenApiTypes.INT, OpenApiParameter.QUERY),
            OpenApiParameter("item_id", OpenApiTypes.UUID, OpenApiParameter.QUERY),
            OpenApiParameter("store_id", OpenApiTypes.UUID, OpenApiParameter.QUERY),
            OpenApiParameter(
                "status",
                OpenApiTypes.STR,
                OpenApiParameter.QUERY,
                enum=StockBatchStatus.values,
            ),
        ],
        responses={200: StockBatchSerializer(many=True), 400: dict, 401: dict, 403: dict},
        tags=["Inventory"],
    )
    def get(self, request):
        queryset = StockBatch.objects.select_related("inventory_item", "store")
        item_id = _uuid_filter(request, "item_id")
        store_id = _uuid_filter(request, "store_id")
        if item_id:
            queryset = queryset.filter(inventory_item_id=item_id)
        if store_id:
            queryset = queryset.filter(store_id=store_id)
        status_filter = request.query_params.get("status")
        if status_filter:
            if status_filter not in StockBatchStatus.values:
                raise ValidationError({"status": "Unsupported batch status."})
            queryset = queryset.filter(status=status_filter)
        return paginate_queryset(queryset, request, StockBatchSerializer)
