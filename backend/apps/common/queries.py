from rest_framework.exceptions import ValidationError

from .pagination import NextCarePageNumberPagination


def parse_bool_param(request, param_name: str) -> bool | None:
    """Parse strict true/false boolean query parameters (or None when omitted)."""
    raw = request.query_params.get(param_name)
    if raw is None or raw == "":
        return None
    normalized = raw.strip().lower()
    if normalized in {"true", "1", "yes"}:
        return True
    if normalized in {"false", "0", "no"}:
        return False
    raise ValidationError({param_name: "Must be a boolean ('true' or 'false')."})


def parse_ordering_param(
    request, *, allowed: tuple[str, ...], default: str
) -> str:
    """Validate query `ordering` against an explicit allow-list."""
    raw = request.query_params.get("ordering")
    if raw is None or raw.strip() == "":
        return default
    candidate = raw.strip()
    if candidate not in allowed:
        raise ValidationError(
            {"ordering": f"Unsupported ordering '{candidate}'. Allowed: {', '.join(allowed)}."}
        )
    return candidate


def paginate_queryset(queryset, request, serializer_class, *, context=None):
    """Apply standard NextCarePageNumberPagination and return DRF Response."""
    paginator = NextCarePageNumberPagination()
    page = paginator.paginate_queryset(queryset, request)
    serializer = serializer_class(page, many=True, context=context or {})
    return paginator.get_paginated_response(serializer.data)
