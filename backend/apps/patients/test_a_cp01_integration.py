from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import close_old_connections
from rest_framework.test import APIClient

from apps.patients.dependencies import shared_dependency_status
from apps.patients.models import Patient

DEP_STATUS = shared_dependency_status()
HAS_A_CP01 = (
    DEP_STATUS["administration_next_sequence"]
    and DEP_STATUS["common_request_idempotency"]
    and DEP_STATUS["iam_portal_permission"]
)

SKIP_REASON = (
    "BLOCKED — SHARED DEPENDENCY: P01-A-CP01 "
    "(administration.next_sequence, common.RequestIdempotency, iam.PortalPermission) "
    "not yet merged/accepted in integration/sprint-01."
)


@pytest.mark.skipif(not HAS_A_CP01, reason=SKIP_REASON)
@pytest.mark.django_db(transaction=True)
def test_a_cp01_live_uhid_and_idempotency_concurrent_pg_registration():
    """Real PostgreSQL concurrency test activated once P01-A-CP01 merges."""
    from apps.patients.tests import _attach_session, _seed_iam_patient_fixtures

    fx = _seed_iam_patient_fixtures()

    def submit_same_key(_idx: int):
        close_old_connections()
        c = APIClient()
        _attach_session(c, fx["rec_user"], fx["rec_grant"])
        return c.post(
            "/api/v1/patients/",
            data={"first_name": "Concurrent", "approximate_age": 31},
            format="json",
            HTTP_IDEMPOTENCY_KEY="live-concurrent-key-1",
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(submit_same_key, [1, 2]))

    codes = sorted(r.status_code for r in responses)
    assert codes in ([200, 201], [201, 409])
    assert Patient.objects.count() == 1
