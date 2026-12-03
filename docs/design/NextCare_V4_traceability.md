# NextCare V4 — Requirements traceability

Source: TN-LKSH-NC-BRD-FRD-001, FRD §§9–52 and SRS §55. Screen labels and ownership below are proposed design mappings, not source-defined role grants.

| FRD section | Module | Portal index (zero-based) | Screen previews | Status |
|---|---|---:|---|---|
| 9 | HOSPITAL ADMINISTRATION | 0 | Hospital settings, Department directory | Preview only |
| 10 | USER MANAGEMENT AND ACCESS CONTROL | 0 | User accounts, Access review | Preview only |
| 11 | PATIENT REGISTRATION AND MANAGEMENT | 2 | Patient directory, Registration | Preview only |
| 12 | APPOINTMENT MANAGEMENT | 2 | Appointment calendar, Booking requests | Preview only |
| 13 | QUEUE AND TOKEN MANAGEMENT | 2 | Token board, Waiting queue | Preview only |
| 14 | OUTPATIENT DEPARTMENT MANAGEMENT | 3 | Consultation queue, Visit notes | Preview only |
| 15 | ELECTRONIC MEDICAL RECORDS | 3 | Clinical timeline, Allergies | Preview only |
| 16 | PRESCRIPTION MANAGEMENT | 3 | Prescription review, Medication orders | Preview only |
| 17 | EMERGENCY AND CASUALTY MANAGEMENT | 4 | Triage board, Emergency census | Preview only |
| 18 | INPATIENT DEPARTMENT MANAGEMENT | 6 | Admission board, Discharge readiness | Preview only |
| 19 | WARD AND BED MANAGEMENT | 6 | Bed map, Transfer requests | Preview only |
| 20 | NURSING MANAGEMENT | 5 | Medication schedule, Shift handover | Preview only |
| 21 | INTENSIVE CARE UNIT MANAGEMENT | 7 | Critical observations, ICU census | Preview only |
| 22 | OPERATION THEATRE MANAGEMENT | 8 | Surgery schedule, Safety checklist | Preview only |
| 23 | MATERNITY AND NEWBORN MANAGEMENT | 9 | Maternal census, Newborn register | Preview only |
| 24 | LABORATORY INFORMATION SYSTEM | 10 | Sample tracking, Result approval | Preview only |
| 25 | RADIOLOGY MANAGEMENT | 11 | Imaging worklist, Report review | Preview only |
| 26 | PHARMACY MANAGEMENT | 13 | Dispensing queue, Batch expiry | Preview only |
| 27 | BLOOD BANK MANAGEMENT | 12 | Blood requests, Unit inventory | Preview only |
| 28 | BILLING AND INVOICING | 14 | Invoice register, Charge review | Preview only |
| 29 | PAYMENTS AND REFUNDS | 14 | Payment register, Refund review | Preview only |
| 30 | INSURANCE AND TPA MANAGEMENT | 15 | Claims worklist, TPA review | Preview only |
| 31 | GOVERNMENT HEALTHCARE SCHEMES | 15 | Scheme eligibility, Authorization | Preview only |
| 32 | FINANCE AND ACCOUNTING | 16 | Journal register, Reconciliation | Preview only |
| 33 | HUMAN RESOURCE MANAGEMENT | 17 | Employee directory, Onboarding | Preview only |
| 34 | ATTENDANCE AND SHIFT MANAGEMENT | 17 | Shift roster, Attendance | Preview only |
| 35 | PAYROLL MANAGEMENT | 17 | Payroll review, Pay statements | Preview only |
| 36 | PROCUREMENT MANAGEMENT | 18 | Purchase orders, Receiving | Preview only |
| 37 | INVENTORY MANAGEMENT | 18 | Stock register, Reorder queue | Preview only |
| 38 | ASSET AND EQUIPMENT MANAGEMENT | 19 | Equipment register, Maintenance | Preview only |
| 39 | HOUSEKEEPING AND LAUNDRY | 19 | Cleaning board, Laundry | Preview only |
| 40 | DIETARY AND KITCHEN MANAGEMENT | 19 | Meal requests, Diet orders | Preview only |
| 41 | CENTRAL STERILE SERVICES DEPARTMENT | 19 | Sterilization batches, Issue register | Preview only |
| 42 | AMBULANCE MANAGEMENT | 4 | Ambulance dispatch, Trip register | Preview only |
| 43 | MORTUARY MANAGEMENT | 19 | Mortuary register, Release review | Preview only |
| 44 | PATIENT PORTAL | 22 | My appointments, My reports, My bills | Preview only |
| 45 | TELEMEDICINE MANAGEMENT | 3 | Teleconsultation schedule, Visit requests | Preview only |
| 46 | COMMUNICATION AND NOTIFICATIONS | 0 | Notification templates, Delivery log | Preview only |
| 47 | RURAL HEALTHCARE AND ACCESSIBILITY | 2 | Assisted registration, Outreach requests | Preview only |
| 48 | MEDICAL RECORDS DEPARTMENT | 20 | Record requests, Disclosure review | Preview only |
| 49 | QUALITY AND INCIDENT MANAGEMENT | 21 | Incident register, Corrective actions | Preview only |
| 50 | MANAGEMENT DASHBOARDS AND REPORTS | 1 | KPI dashboard, Report filters | Preview only |
| 51 | HOSPITAL WEBSITE | 23 | Hospital services, Contact | Preview only |
| 52 | ADMINISTRATION, AUDIT AND BACKUP | 0 | Audit log, Backup status | Preview only |

## Verification boundaries

- Exact light background and semantic tokens added; Inter is a preferred font with system fallback, not bundled. Hospital logo remains unapproved.
- 24 portal entries; 23 authenticated demo workspaces and one public website. All 44 sections mapped; public website is a service preview. Department metrics are illustrative; most module screens are generic searchable registers, not purpose-built transaction forms.
- Telugu is a limited gateway/heading demonstration, not full translation. CSV and browser print are demonstrations, not ReportLab/openpyxl output or validated clinical documents.
- Patient scoping and route restrictions are illustrative client-side checks only; no real IAM, MFA, clinical approval engine, audit persistence or WebSockets.
- Production WCAG, contrast, performance, security and clinical acceptance remain unverified.
