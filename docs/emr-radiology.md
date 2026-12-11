# Radiology reports in the EMR timeline

The patient timeline returns a `radiology_integration` feed scoped to the same authorized encounters as the current page. Each entry contains the report and order references, originating encounter ID, procedure and modality, study completion time, release time, approving radiologist, version, findings, impression and recommendations.

An in-progress amendment leaves the latest released version visible. The PDF route under `/api/v1/emr/patients/{patient_id}/radiology-reports/{report_id}/versions/{version}/pdf/` serves that exact version and checks the same staff permissions and encounter scope as the timeline. Older approved and released versions remain eligible for authorized exact-version retrieval. Successful downloads are audited and use private, no-store caching.

Study attachments require the shared DocumentFile service. FR-RAD remains work in progress pending its outstanding acceptance checks.
