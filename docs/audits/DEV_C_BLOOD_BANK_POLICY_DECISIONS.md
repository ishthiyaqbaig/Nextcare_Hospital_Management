# Blood Bank clinical decision register

The implemented FR-BBK boundary is intentionally limited to audited, idempotent OPD request intake and hospital-scoped review. The following workflows require clinical governance or canonical contracts before implementation.

| Requirement | Missing policy or contract | Why blocked | Required authority | Implementation after approval |
|---|---|---|---|---|
| Donor eligibility/deferral | Approved criteria and confidential data policy | Software must not invent eligibility thresholds | Transfusion governance | Donor/deferral records with audited decisions |
| Collection and unit identification | Unit label, collection and custody standard | Traceability identifiers are undefined | Blood bank lead | Immutable unit lifecycle records |
| Component preparation/storage/expiry | Component, storage and expiry rules | Unsafe to derive clinical validity | Blood bank lead | Controlled component lifecycle |
| Screening/quarantine/release | Validated screening result contract and release authority | No approved status criteria or lab reference | Lab and transfusion governance | Authorized transitions and quarantine enforcement |
| Cross-match/reservation/issue | Compatibility policy and reservation authority | Patient safety decision cannot be inferred | Transfusion governance | Idempotent reservations and authorized issue |
| Return/disposal/traceability | Custody, disposition and incident policy | Final disposition requirements are undefined | Quality/transfusion governance | Donor-to-recipient audited traceability |

Until these decisions are approved, `/api/v1/blood-bank/encounters/{id}/requests/` remains the supported workflow. It derives patient and hospital identity from the canonical OPD encounter, rejects unauthorized doctors, protects replay with a submission UUID, and emits an audit event.
