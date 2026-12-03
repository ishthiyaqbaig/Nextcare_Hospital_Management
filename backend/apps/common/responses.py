from django.utils import timezone
from rest_framework.response import Response


def api_success(data, *, request=None, status=200, pagination=None, links=None):
    """Build standard NextCare JSON success envelope (File 02 §3.2)."""
    request_id = getattr(request, "request_id", None) if request is not None else None
    payload = {
        "data": data,
        "meta": {
            "request_id": request_id,
            "timestamp": timezone.now().isoformat(),
            "pagination": pagination,
        },
        "links": links,
    }
    return Response(payload, status=status)
