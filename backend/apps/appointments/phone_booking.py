from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from apps.common.queries import paginate_queryset
from apps.common.responses import api_success

from .models import DoctorProfile, PhoneBookingRequest
from .permissions import AppointmentPortalPermission


class CallbackForm(serializers.ModelSerializer):
    phone = serializers.RegexField(r"^\+?[1-9][0-9]{9,14}$")
    doctor = serializers.PrimaryKeyRelatedField(queryset=DoctorProfile.objects.filter(is_available_for_booking=True, user__is_active=True), required=False, allow_null=True)
    doctor_name = serializers.CharField(source="doctor.display_name", read_only=True, default=None)

    class Meta:
        model = PhoneBookingRequest
        fields = ("id", "phone", "doctor", "doctor_name", "created_at")
        read_only_fields = ("id", "created_at")


class CallbackThrottle(SimpleRateThrottle):
    scope = "booking_callback"
    rate = "10/hour"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class RequestCallback(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [CallbackThrottle]

    @extend_schema(request=CallbackForm, responses={201: dict}, tags=["Appointments"])
    def post(self, request):
        form = CallbackForm(data=request.data)
        form.is_valid(raise_exception=True)
        form.save()
        return api_success({"received": True}, status=201, request=request)


class ReceptionCallbacks(APIView):
    permission_classes = [AppointmentPortalPermission]
    allowed_workspaces = ("reception",)
    allowed_role_codes = ("R-05",)
    permission_map = {"GET": [("FR-APT", "appointment", "view")], "POST": [("FR-APT", "appointment", "create")]}

    @extend_schema(responses={200: dict}, tags=["Appointments"])
    def get(self, request):
        pending = PhoneBookingRequest.objects.filter(handled=False).select_related("doctor__user").order_by("created_at", "pk")
        return paginate_queryset(pending, request, CallbackForm)

    @extend_schema(
        request=inline_serializer("HandleCallback", fields={"id": serializers.IntegerField(min_value=1)}),
        responses={200: dict},
        tags=["Appointments"],
    )
    def post(self, request):
        key = serializers.IntegerField(min_value=1).run_validation(request.data.get("id"))
        PhoneBookingRequest.objects.filter(pk=key).update(handled=True)
        return api_success({"handled": True}, request=request)
