from unittest.mock import patch

from apps.cssd.contracts import validate_sterile_batch_for_ot


def test_ot_sterile_batch_contract_fails_closed_for_unknown_batch():
    with patch("apps.cssd.contracts.SterilizationBatch.objects") as batches:
        batches.select_related.return_value.filter.return_value.first.return_value = None
        result = validate_sterile_batch_for_ot(
            hospital_id="hospital-id",
            batch_number="unknown",
            instrument_pack_code="pack-1",
        )

    assert result["status"] == "failed"
    assert result["details"]["reason"] == "BATCH_NOT_FOUND"
