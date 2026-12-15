from decimal import Decimal

from django.db import transaction
from django.db.models import DecimalField, Sum, Value
from django.db.models.functions import Coalesce
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.administration.models import HospitalProfile
from apps.billing.access import request_hospital_id
from apps.common.audit import record_audit_event
from apps.common.pagination import NextCarePageNumberPagination
from apps.common.responses import api_success
from apps.iam.models import PermissionAction
from apps.iam.permissions import PortalPermission

from .models import (
    FinanceAccount,
    FinancePostingMapping,
    FinancialPeriod,
    JournalEntry,
    JournalEntryStatus,
    JournalLine,
)
from .serializers import (
    FinanceAccountPatchSerializer,
    FinanceAccountSerializer,
    FinancePostingMappingSerializer,
    FinancialPeriodSerializer,
    JournalEntryCreateSerializer,
    JournalEntrySerializer,
    JournalEntryUpdateSerializer,
)
from .services import (
    close_financial_period,
    create_journal_entry,
    post_journal_entry,
    post_payroll_accounting_batch,
    update_draft_journal_entry,
)


class FinanceScopedView(APIView):
    permission_classes = [IsAuthenticated, PortalPermission]
    allowed_workspaces = ["finance"]
    audit_module_code = "FR-FIN"

    def hospital_id(self, request):
        return request_hospital_id(request)


class FinanceAccountListCreateView(FinanceScopedView):
    audit_resource_type = "FinanceAccount"
    permission_map = {
        "GET": [("FR-FIN", "account", PermissionAction.VIEW)],
        "POST": [("FR-FIN", "account", PermissionAction.CONFIGURE)],
    }

    @extend_schema(responses={200: FinanceAccountSerializer(many=True)})
    def get(self, request):
        qs = FinanceAccount.objects.filter(hospital_id=self.hospital_id(request)).select_related("parent")
        page = NextCarePageNumberPagination()
        rows = page.paginate_queryset(qs, request, view=self)
        return page.get_paginated_response(FinanceAccountSerializer(rows, many=True).data)

    @extend_schema(request=FinanceAccountSerializer, responses={201: FinanceAccountSerializer})
    def post(self, request):
        serializer = FinanceAccountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        parent = serializer.validated_data.get("parent")
        hospital_id = self.hospital_id(request)
        if parent and parent.hospital_id != hospital_id:
            raise NotFound("Parent account was not found.")
        with transaction.atomic():
            account = serializer.save(hospital_id=hospital_id, created_by_id=request.user.id, updated_by_id=request.user.id)
            record_audit_event(request=request, actor_user=request.user, action="finance.account.created", module_code="FR-FIN", resource_type="FinanceAccount", resource_id=account.id, after_snapshot={"code": account.code, "account_type": account.account_type})
        return api_success(FinanceAccountSerializer(account).data, request=request, status=status.HTTP_201_CREATED)


class FinanceAccountDetailView(FinanceScopedView):
    audit_resource_type = "FinanceAccount"
    permission_map = {
        "GET": [("FR-FIN", "account", PermissionAction.VIEW)],
        "PATCH": [("FR-FIN", "account", PermissionAction.CONFIGURE)],
    }

    def get_object(self, request, account_id, *, lock=False):
        qs = FinanceAccount.objects.filter(id=account_id, hospital_id=self.hospital_id(request))
        if lock:
            qs = qs.select_for_update()
        account = qs.first()
        if account is None:
            raise NotFound("Finance account was not found.")
        return account

    @extend_schema(responses={200: FinanceAccountSerializer})
    def get(self, request, account_id):
        return api_success(FinanceAccountSerializer(self.get_object(request, account_id)).data, request=request)

    @extend_schema(request=FinanceAccountPatchSerializer, responses={200: FinanceAccountSerializer})
    def patch(self, request, account_id):
        with transaction.atomic():
            account = self.get_object(request, account_id, lock=True)
            serializer = FinanceAccountPatchSerializer(account, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            before = {"name": account.name, "is_postable": account.is_postable, "is_active": account.is_active}
            account = serializer.save(updated_by_id=request.user.id)
            record_audit_event(request=request, actor_user=request.user, action="finance.account.updated", module_code="FR-FIN", resource_type="FinanceAccount", resource_id=account.id, before_snapshot=before, after_snapshot={"name": account.name, "is_postable": account.is_postable, "is_active": account.is_active})
        return api_success(FinanceAccountSerializer(account).data, request=request)


class FinancialPeriodListCreateView(FinanceScopedView):
    audit_resource_type = "FinancialPeriod"
    permission_map = {
        "GET": [("FR-FIN", "period", PermissionAction.VIEW)],
        "POST": [("FR-FIN", "period", PermissionAction.CONFIGURE)],
    }

    @extend_schema(responses={200: FinancialPeriodSerializer(many=True)})
    def get(self, request):
        qs = FinancialPeriod.objects.filter(hospital_id=self.hospital_id(request))
        page = NextCarePageNumberPagination()
        rows = page.paginate_queryset(qs, request, view=self)
        return page.get_paginated_response(FinancialPeriodSerializer(rows, many=True).data)

    @extend_schema(request=FinancialPeriodSerializer, responses={201: FinancialPeriodSerializer})
    def post(self, request):
        serializer = FinancialPeriodSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        hospital_id = self.hospital_id(request)
        starts_on, ends_on = serializer.validated_data["starts_on"], serializer.validated_data["ends_on"]
        with transaction.atomic():
            if not HospitalProfile.objects.select_for_update().filter(id=hospital_id).exists():
                raise NotFound("Hospital was not found.")
            if FinancialPeriod.objects.filter(hospital_id=hospital_id, starts_on__lte=ends_on, ends_on__gte=starts_on).exists():
                raise ValidationError({"period": "Financial periods for this hospital may not overlap."})
            period = serializer.save(hospital_id=hospital_id, created_by_id=request.user.id, updated_by_id=request.user.id)
            record_audit_event(request=request, actor_user=request.user, action="finance.period.created", module_code="FR-FIN", resource_type="FinancialPeriod", resource_id=period.id, after_snapshot={"starts_on": str(period.starts_on), "ends_on": str(period.ends_on)})
        return api_success(FinancialPeriodSerializer(period).data, request=request, status=status.HTTP_201_CREATED)


class JournalEntryListCreateView(FinanceScopedView):
    audit_resource_type = "JournalEntry"
    permission_map = {
        "GET": [("FR-FIN", "journal_entry", PermissionAction.VIEW)],
        "POST": [("FR-FIN", "journal_entry", PermissionAction.CREATE)],
    }

    @extend_schema(responses={200: JournalEntrySerializer(many=True)})
    def get(self, request):
        qs = JournalEntry.objects.filter(hospital_id=self.hospital_id(request)).prefetch_related("lines__account")
        if request.query_params.get("status") in JournalEntryStatus.values:
            qs = qs.filter(status=request.query_params["status"])
        page = NextCarePageNumberPagination()
        rows = page.paginate_queryset(qs, request, view=self)
        return page.get_paginated_response(JournalEntrySerializer(rows, many=True).data)

    @extend_schema(request=JournalEntryCreateSerializer, responses={201: JournalEntrySerializer})
    def post(self, request):
        serializer = JournalEntryCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry = create_journal_entry(hospital_id=self.hospital_id(request), actor=request.user, request=request, data=serializer.validated_data)
        return api_success(JournalEntrySerializer(entry).data, request=request, status=status.HTTP_201_CREATED)


class JournalEntryPostView(FinanceScopedView):
    audit_resource_type = "JournalEntry"
    permission_map = {"POST": [("FR-FIN", "journal_entry", PermissionAction.APPROVE)]}

    @extend_schema(request=None, responses={200: JournalEntrySerializer})
    def post(self, request, entry_id):
        entry = post_journal_entry(hospital_id=self.hospital_id(request), entry_id=entry_id, actor=request.user, request=request)
        return api_success(JournalEntrySerializer(entry).data, request=request)


class JournalEntryDetailView(FinanceScopedView):
    audit_resource_type = "JournalEntry"
    permission_map = {"PATCH": [("FR-FIN", "journal_entry", PermissionAction.UPDATE)]}

    @extend_schema(request=JournalEntryUpdateSerializer, responses={200: JournalEntrySerializer})
    def patch(self, request, entry_id):
        serializer = JournalEntryUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry = update_draft_journal_entry(hospital_id=self.hospital_id(request), entry_id=entry_id, actor=request.user, request=request, data=serializer.validated_data)
        return api_success(JournalEntrySerializer(entry).data, request=request)


class TrialBalanceView(FinanceScopedView):
    audit_resource_type = "TrialBalance"
    required_permissions = [("FR-FIN", "report", PermissionAction.VIEW)]

    @extend_schema(responses={200: dict})
    def get(self, request):
        hospital_id = self.hospital_id(request)
        qs = JournalLine.objects.filter(entry__hospital_id=hospital_id, entry__status=JournalEntryStatus.POSTED)
        period_id = request.query_params.get("period_id")
        if period_id:
            if not FinancialPeriod.objects.filter(id=period_id, hospital_id=hospital_id).exists():
                raise NotFound("Financial period was not found.")
            qs = qs.filter(entry__period_id=period_id)
        rows = qs.values("account_id", "account__code", "account__name", "account__account_type").annotate(
            debit=Coalesce(Sum("debit"), Value(Decimal("0.00")), output_field=DecimalField(max_digits=18, decimal_places=2)),
            credit=Coalesce(Sum("credit"), Value(Decimal("0.00")), output_field=DecimalField(max_digits=18, decimal_places=2)),
        ).order_by("account__code")
        data = []
        for row in rows:
            debit, credit = row["debit"], row["credit"]
            normal_debit = row["account__account_type"] in {"asset", "expense"}
            balance = debit - credit if normal_debit else credit - debit
            data.append({"account_id": row["account_id"], "account_code": row["account__code"], "account_name": row["account__name"], "debit": f"{debit:.2f}", "credit": f"{credit:.2f}", "balance": f"{balance:.2f}"})
        return api_success(data, request=request)


class GeneralLedgerView(FinanceScopedView):
    audit_resource_type = "GeneralLedger"
    required_permissions = [("FR-FIN", "report", PermissionAction.VIEW)]

    @extend_schema(responses={200: dict})
    def get(self, request, account_id):
        hospital_id = self.hospital_id(request)
        account = FinanceAccount.objects.filter(id=account_id, hospital_id=hospital_id).first()
        if account is None:
            raise NotFound("Finance account was not found.")
        qs = JournalLine.objects.filter(account=account, entry__hospital_id=hospital_id, entry__status=JournalEntryStatus.POSTED).select_related("entry").order_by("entry__entry_date", "entry__created_at")
        if request.query_params.get("period_id"):
            qs = qs.filter(entry__period_id=request.query_params["period_id"])
        running = 0
        rows = []
        for line in qs:
            movement = line.debit - line.credit if account.account_type in {"asset", "expense"} else line.credit - line.debit
            running += movement
            rows.append({"entry_id": line.entry_id, "entry_number": line.entry.entry_number, "entry_date": line.entry.entry_date.isoformat(), "description": line.description or line.entry.description, "debit": f"{line.debit:.2f}", "credit": f"{line.credit:.2f}", "running_balance": f"{running:.2f}"})
        return api_success({"account": FinanceAccountSerializer(account).data, "entries": rows}, request=request)


class PayrollBatchPostView(FinanceScopedView):
    audit_resource_type = "PayrollAccountingBatch"
    permission_map = {"POST": [("FR-FIN", "journal_entry", PermissionAction.APPROVE)]}

    @extend_schema(request=None, responses={201: JournalEntrySerializer})
    def post(self, request, batch_id):
        entry = post_payroll_accounting_batch(hospital_id=self.hospital_id(request), batch_id=batch_id, actor=request.user, request=request)
        return api_success(JournalEntrySerializer(entry).data, request=request, status=status.HTTP_201_CREATED)


class FinancePostingMappingView(FinanceScopedView):
    audit_resource_type = "FinancePostingMapping"
    permission_map = {
        "GET": [("FR-FIN", "account", PermissionAction.VIEW)],
        "PUT": [("FR-FIN", "account", PermissionAction.CONFIGURE)],
    }

    @extend_schema(responses={200: FinancePostingMappingSerializer(many=True)})
    def get(self, request):
        rows = FinancePostingMapping.objects.filter(
            hospital_id=self.hospital_id(request)
        ).select_related("debit_account", "credit_account").order_by("source_system", "component")
        return api_success(FinancePostingMappingSerializer(rows, many=True).data, request=request)

    @extend_schema(request=FinancePostingMappingSerializer, responses={200: FinancePostingMappingSerializer})
    def put(self, request):
        hospital_id = self.hospital_id(request)
        serializer = FinancePostingMappingSerializer(data=request.data, context={"hospital_id": hospital_id})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            mapping, created = FinancePostingMapping.objects.select_for_update().get_or_create(
                hospital_id=hospital_id,
                source_system=data["source_system"],
                component=data["component"],
                defaults={
                    "debit_account": data["debit_account"],
                    "credit_account": data["credit_account"],
                    "is_active": data.get("is_active", True),
                    "created_by_id": request.user.id,
                    "updated_by_id": request.user.id,
                },
            )
            if not created:
                mapping.debit_account = data["debit_account"]
                mapping.credit_account = data["credit_account"]
                mapping.is_active = data.get("is_active", True)
                mapping.updated_by_id = request.user.id
                mapping.save(update_fields=["debit_account", "credit_account", "is_active", "updated_by_id", "updated_at"])
            record_audit_event(
                request=request, actor_user=request.user,
                action="finance.posting_mapping.configured", module_code="FR-FIN",
                resource_type="FinancePostingMapping", resource_id=mapping.id,
                after_snapshot={"source_system": mapping.source_system, "component": mapping.component,
                    "debit_account_id": str(mapping.debit_account_id), "credit_account_id": str(mapping.credit_account_id),
                    "is_active": mapping.is_active},
            )
        return api_success(FinancePostingMappingSerializer(mapping).data, request=request)


class FinancialPeriodCloseView(FinanceScopedView):
    audit_resource_type = "FinancialPeriod"
    permission_map = {"POST": [("FR-FIN", "period", PermissionAction.CONFIGURE)]}

    @extend_schema(request=None, responses={200: FinancialPeriodSerializer})
    def post(self, request, period_id):
        period = close_financial_period(hospital_id=self.hospital_id(request), period_id=period_id, actor=request.user, request=request)
        return api_success(FinancialPeriodSerializer(period).data, request=request)
