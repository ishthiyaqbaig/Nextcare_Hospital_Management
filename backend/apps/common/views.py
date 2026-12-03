from django.conf import settings
from django.core.cache import cache
from django.db import connections
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from .responses import api_success


class HealthCheckView(APIView):
    """Liveness probe — confirms Django process is responsive."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        summary="Process health check",
        responses={200: dict},
        tags=["System"],
    )
    def get(self, request):
        return api_success(
            {
                "status": "ok",
                "service": "nextcare-backend",
                "design_baseline": settings.NEXTCARE_DESIGN_BASELINE,
                "hospital_code": settings.NEXTCARE_HOSPITAL_CODE,
                "currency": settings.NEXTCARE_CURRENCY,
                "timezone": settings.TIME_ZONE,
            },
            request=request,
        )


class ReadinessCheckView(APIView):
    """Readiness probe — verifies PostgreSQL and Redis reachability without leaking secrets."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        summary="Database and Redis readiness check",
        responses={200: dict, 503: dict},
        tags=["System"],
    )
    def get(self, request):
        db_ok = False
        redis_ok = False

        try:
            with connections["default"].cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            db_ok = True
        except Exception:
            db_ok = False

        try:
            cache.set("nextcare:ready:ping", "pong", timeout=5)
            redis_ok = cache.get("nextcare:ready:ping") == "pong"
        except Exception:
            redis_ok = False

        all_ok = db_ok and redis_ok
        return api_success(
            {
                "status": "ready" if all_ok else "degraded",
                "database": "ok" if db_ok else "unavailable",
                "redis": "ok" if redis_ok else "unavailable",
            },
            request=request,
            status=200 if all_ok else 503,
        )
