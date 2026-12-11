from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.audit.models import AuditEvent
from apps.iam.models import (
    AccountState,
    Permission,
    PermissionAction,
    Role,
    RolePermission,
    ScopeType,
    User,
    UserRole,
    Workspace,
    WorkspaceGrant,
)

from .models import InventoryItem, StockBatch, Store


@pytest.fixture
def inventory_client(db):
    user = User.objects.create_user(
        username="inventory.manager.test",
        password="test-password-123",
        first_name="Inventory",
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    role = Role.objects.create(code="R-13", name="Inventory Manager")
    workspace = Workspace.objects.create(
        portal_index=18,
        slug="supply-chain",
        name="Supply Chain",
        audience="staff",
        requires_grant=True,
    )
    permission_keys = [
        ("master_data", PermissionAction.VIEW),
        ("master_data", PermissionAction.CONFIGURE),
        ("stores", PermissionAction.VIEW),
        ("items", PermissionAction.VIEW),
        ("batches", PermissionAction.VIEW),
    ]
    for resource, action in permission_keys:
        permission = Permission.objects.create(
            module_code="FR-INV", resource_code=resource, action=action
        )
        RolePermission.objects.create(
            role=role, permission=permission, scope_type=ScopeType.HOSPITAL
        )

    now = timezone.now()
    user_role = UserRole.objects.create(
        user=user,
        role=role,
        valid_from=now - timedelta(minutes=1),
        assigned_by=user,
    )
    grant = WorkspaceGrant.objects.create(
        user_role=user_role,
        workspace=workspace,
        valid_from=now - timedelta(minutes=1),
        approved_by=user,
    )
    client = APIClient()
    client.force_authenticate(user=user, token=SimpleNamespace(active_grant_id=grant.id))
    return client


@pytest.mark.django_db
def test_inventory_manager_can_create_and_list_store_and_item(inventory_client):
    store_response = inventory_client.post(
        "/api/v1/inventory/stores/",
        {
            "store_code": "central-01",
            "name": "Central Store",
            "location_description": "Ground floor",
            "store_type": "central",
        },
        format="json",
    )
    assert store_response.status_code == 201, store_response.data
    assert store_response.data["data"]["store_code"] == "CENTRAL-01"

    item_response = inventory_client.post(
        "/api/v1/inventory/items/",
        {
            "item_code": "supply-001",
            "item_name": "Sterile gauze",
            "category": "Dressing",
            "unit_of_measure": "pack",
            "reorder_level": "2.500",
            "is_batch_tracked": True,
            "is_expiry_tracked": True,
        },
        format="json",
    )
    assert item_response.status_code == 201, item_response.data
    assert item_response.data["data"]["item_code"] == "SUPPLY-001"
    assert item_response.data["data"]["reorder_level"] == "2.500"

    item_list = inventory_client.get("/api/v1/inventory/items/?search=Sterile")
    assert item_list.status_code == 200
    assert item_list.data["meta"]["pagination"]["count"] == 1
    assert AuditEvent.objects.filter(module_code="FR-INV", action="inventory.store.created").exists()
    assert AuditEvent.objects.filter(module_code="FR-INV", action="inventory.item.created").exists()


@pytest.mark.django_db
def test_inventory_manager_can_view_batches_but_cannot_mutate_stock_batch(inventory_client):
    store = Store.objects.create(
        store_code="MAIN", name="Main Store", store_type="general"
    )
    item = InventoryItem.objects.create(
        item_code="GLOVE-01",
        item_name="Examination gloves",
        category="PPE",
        unit_of_measure="box",
        reorder_level=Decimal("1.000"),
        is_batch_tracked=True,
    )
    batch = StockBatch.objects.create(
        inventory_item=item,
        store=store,
        batch_number="LOT-A",
        received_at=timezone.now(),
        unit_cost=Decimal("10.00"),
        quantity_on_hand=Decimal("4.000"),
    )

    response = inventory_client.get(
        f"/api/v1/inventory/batches/?item_id={item.id}&store_id={store.id}"
    )
    assert response.status_code == 200
    assert response.data["data"][0]["id"] == str(batch.id)
    assert response.data["data"][0]["quantity_on_hand"] == "4.000"
    assert inventory_client.post("/api/v1/inventory/batches/", {}, format="json").status_code == 405


@pytest.mark.django_db
def test_inventory_requires_authentication():
    client = APIClient()
    response = client.post(
        "/api/v1/inventory/items/",
        {
            "item_code": "BAD-01",
            "item_name": "Invalid item",
            "category": "General",
            "unit_of_measure": "each",
            "reorder_level": "-1.000",
        },
        format="json",
    )
    assert response.status_code == 401


@pytest.mark.django_db
def test_inventory_rejects_negative_reorder_level(inventory_client):
    response = inventory_client.post(
        "/api/v1/inventory/items/",
        {
            "item_code": "BAD-01",
            "item_name": "Invalid item",
            "category": "General",
            "unit_of_measure": "each",
            "reorder_level": "-1.000",
        },
        format="json",
    )
    assert response.status_code == 400


@pytest.mark.django_db
def test_inventory_rejects_wrong_role(inventory_client):
    client = APIClient()
    wrong_role_user = User.objects.create_user(
        username="inventory.out.of.scope.test",
        password="test-password-123",
        first_name="Out Of Scope",
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    role = Role.objects.create(code="R-03", name="Doctor")
    workspace = Workspace.objects.get(slug="supply-chain")
    now = timezone.now()
    assignment = UserRole.objects.create(
        user=wrong_role_user,
        role=role,
        valid_from=now - timedelta(minutes=1),
        assigned_by=wrong_role_user,
    )
    grant = WorkspaceGrant.objects.create(
        user_role=assignment,
        workspace=workspace,
        valid_from=now - timedelta(minutes=1),
        approved_by=wrong_role_user,
    )
    client.force_authenticate(
        user=wrong_role_user, token=SimpleNamespace(active_grant_id=grant.id)
    )
    response = client.get("/api/v1/inventory/items/")
    assert response.status_code == 403


@pytest.mark.django_db
def test_inventory_rejects_empty_master_data_patches(inventory_client):
    store = Store.objects.create(
        store_code="PATCH-STORE", name="Patch Store", store_type="general"
    )
    item = InventoryItem.objects.create(
        item_code="PATCH-ITEM",
        item_name="Patch Item",
        category="General",
        unit_of_measure="each",
        reorder_level=Decimal("0.000"),
    )

    store_response = inventory_client.patch(
        f"/api/v1/inventory/stores/{store.id}/", {}, format="json"
    )
    item_response = inventory_client.patch(
        f"/api/v1/inventory/items/{item.id}/", {}, format="json"
    )

    assert store_response.status_code == 400
    assert item_response.status_code == 400
    assert not AuditEvent.objects.filter(
        module_code="FR-INV", action__endswith=".updated"
    ).exists()
