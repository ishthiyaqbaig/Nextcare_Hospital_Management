# Frontend/backend integration matrix

## Scope and status definitions

Inventory denominator: **44 functional-module codes** in `docs/frontend/MODULE_IMPLEMENTATION_MATRIX.md`. This is a module-level action-family map, not a count of every individual clickable control. The source BRD/FRD/SRS and role-dashboard UX specification are unavailable, so requirement IDs and approved acceptance rules cannot be fabricated. Route and component names below follow `docs/frontend/MODULE_ROUTE_REGISTER.md` and the current module registry. “API-backed” means a screen calls its feature API; it does not mean its complete persistence/downstream lifecycle has been independently tested.

| Code / module | Workspace route | Component / action family | API / backend handler family | Data / permission evidence | Initial status → verified status |
|---|---|---|---|---|---|
| ADM Administration | `/portal/administration/modules/ADM` | `AdministrationWorkspace`; settings and department directory | `/administration/`; `apps.administration` | Hospital config/department models; FR-ADM scopes | PARTIAL → NOT VERIFIED end-to-end |
| IAM User/access | `/portal/administration/modules/IAM` | `AdministrationWorkspace`; accounts, roles/grants | `/auth/`, `/iam/`; `apps.iam` | User/role/grant/session; workspace and scoped role checks | PARTIAL → NOT VERIFIED end-to-end |
| PAT Patients | `/portal/reception/modules/PAT` | `PatientDirectoryPanel`, registration | `/patients/`; `apps.patients` | Canonical patient; FR-PAT permissions | PARTIAL → NOT VERIFIED end-to-end |
| APT Appointments | `/portal/reception/modules/APT` | `AppointmentsWorkspace`; booking/approval/check-in | `/appointments/`; `apps.appointments` | Appointment/doctor schedule; FR-APT scope | PARTIAL → NOT VERIFIED end-to-end |
| QUE Queue | `/portal/reception/modules/QUE` | `QueueWorkspace`; issue/call/skip/recall | `/queue/`; `apps.opd` | Queue token/sequence; FR-QUE permission | PARTIAL → NOT VERIFIED end-to-end |
| OPD Outpatient | `/portal/doctor/modules/OPD` | `DoctorWorkspace`; encounter worklist/notes | `/opd/`; `apps.opd` | Encounter; FR-OPD scope | PARTIAL → NOT VERIFIED end-to-end |
| EMR Records | `/portal/doctor/modules/EMR` | Encounter-scoped EMR panels | `/emr/`; `apps.emr` | Encounter/record; patient and encounter scope | PARTIAL → NOT VERIFIED end-to-end |
| RX Prescriptions | `/portal/doctor/modules/RX` | `PrescriptionPanel`; create/review | `/prescriptions/`; `apps.prescriptions` | Prescription; FR-RX permission | PARTIAL → NOT VERIFIED end-to-end |
| ER Emergency | `/portal/emergency/modules/ER` | `demoWorkspace`; synthetic preview actions | No frontend API call; backend `apps.emergency` exists | Demo allowlist only; not a security boundary | MOCK ONLY → NOT INTEGRATED |
| IPD Inpatient | `/portal/ipd/modules/IPD` | `demoWorkspace`; synthetic preview actions | No frontend API call; backend `apps.ipd` exists | Demo allowlist only | MOCK ONLY → NOT INTEGRATED |
| BED Ward/beds | `/portal/ipd/modules/BED` | `demoWorkspace`; synthetic preview actions | No frontend API call; backend `apps.beds` exists | Demo allowlist only | MOCK ONLY → NOT INTEGRATED |
| NUR Nursing | `/portal/nursing/modules/NUR` | `NursingWorkspace`; assessment/handover | `/nursing/`; `apps.nursing` | Nursing records; assigned scope | PARTIAL → NOT VERIFIED end-to-end |
| ICU Intensive care | `/portal/icu/modules/ICU` | `demoWorkspace`; synthetic preview actions | No frontend API call; backend `apps.icu` exists | Demo allowlist only | MOCK ONLY → NOT INTEGRATED |
| OT Operation theatre | `/portal/operation-theatre/modules/OT` | `demoWorkspace`; synthetic preview actions | No frontend API call; backend `apps.operation_theatre` exists | Demo allowlist only | MOCK ONLY → NOT INTEGRATED |
| MAT Maternity | `/portal/maternity/modules/MAT` | `demoWorkspace`; synthetic preview actions | No frontend API call; backend `apps.maternity` exists | Demo allowlist only; BBK policy boundary | MOCK ONLY → NOT INTEGRATED |
| LAB Laboratory | `/portal/laboratory/modules/LAB` | `DiagnosticsWorkspace`; sample/result review | `/laboratory/`; `apps.laboratory` | Orders/samples/results; lab permission | PARTIAL → NOT VERIFIED end-to-end |
| RAD Radiology | `/portal/radiology/modules/RAD` | `RadiologyWorkspace`; image/report review | `/radiology/`, `/emr/`; `apps.radiology`, `apps.emr` | Imaging/report; encounter scope | PARTIAL → NOT VERIFIED end-to-end |
| PHM Pharmacy | `/portal/pharmacy/modules/PHM` | `PharmacyQueue`; prescription queue | `/prescriptions/`; `apps.prescriptions`, `apps.inventory` | Prescription queue; dispense API lacks frontend flow | PARTIAL → PARTIAL (UI gap) |
| BBK Blood bank | `/portal/blood-bank/modules/BBK` | `BloodRequests`, `BloodBankUnits` | `/blood-bank/`; `apps.blood_bank` | Requests and units; release approvals/policy unresolved | PARTIAL → BLOCKED for unit issue |
| BIL Billing | `/portal/billing/modules/BIL` | `BillingWorkspace`; invoices/charge review | `/billing/`; `apps.billing` | Invoice/charge; billing permission | PARTIAL → NOT VERIFIED end-to-end |
| PAY Payments | `/portal/billing/modules/PAY` | `BillingWorkspace`; collect/refund | `/payments/`, billing payment resources; `apps.payments` | Payment/refund; finance audit | PARTIAL → NOT VERIFIED end-to-end |
| INS Insurance | `/portal/insurance/modules/INS` | `demoWorkspace`; synthetic claims | No frontend API call; backend `apps.insurance` exists | Payer agreement/mapping required | MOCK ONLY → NOT INTEGRATED |
| GOV Government schemes | `/portal/insurance/modules/GOV` | `demoWorkspace`; synthetic scheme claims | No frontend API call; backend `apps.government_schemes` exists | Scheme mapping/approval required | MOCK ONLY → NOT INTEGRATED |
| FIN Finance | `/portal/finance/modules/FIN` | `FinanceWorkspace`; collections/refunds | `/payments/`; `apps.finance`, `apps.payments` | Posting APIs exist; journal/settlement/expenses gaps | PARTIAL → PARTIAL (UI gap) |
| HR Human resources | `/portal/hrms/modules/HR` | `HrWorkspace`; employee/onboarding | `/hr/`; `apps.hr` | Employee; FR-HR | PARTIAL → NOT VERIFIED end-to-end |
| ATT Attendance | `/portal/hrms/modules/ATT` | `AttendanceWorkspace`; shifts/attendance | `/attendance/`; `apps.attendance` | Attendance; R-12 operation checks | PARTIAL → NOT VERIFIED end-to-end |
| PRL Payroll | `/portal/hrms/modules/PRL` | `PayrollWorkspace`; payroll/pay statements | `/payroll/`; `apps.payroll` | Payroll; HR/payroll grants | PARTIAL → NOT VERIFIED end-to-end |
| PRO Procurement | `/portal/supply-chain/modules/PRO` | `demoWorkspace`; synthetic purchasing | No frontend API call; backend `apps.procurement` exists | Demo allowlist only | MOCK ONLY → NOT INTEGRATED |
| INV Inventory | `/portal/supply-chain/modules/INV` | `demoWorkspace`; synthetic stock | No frontend API call; backend `apps.inventory` exists | Demo allowlist only | MOCK ONLY → NOT INTEGRATED |
| AST Assets | `/portal/facilities/modules/AST` | `AssetWorkspace`; equipment/maintenance | `/assets/`; `apps.assets` | Asset/maintenance; Facilities grant | PARTIAL → NOT VERIFIED end-to-end |
| HSK Housekeeping | `/portal/facilities/modules/HSK` | `HousekeepingWorkspace`; jobs/linen | `/housekeeping/`; `apps.housekeeping` | Housekeeping/linen; laundry parity incomplete | PARTIAL → PARTIAL (UI gap) |
| DIE Dietary | `/portal/facilities/modules/DIE` | `DietaryWorkspace`; meals/diet | `/dietary/`; `apps.dietary` | Meal/diet request; Facilities grant | PARTIAL → NOT VERIFIED end-to-end |
| CSSD Sterile services | `/portal/facilities/modules/CSSD` | `CssdWorkspace`; batches/issue | `/cssd/`; `apps.cssd` | Sterilization batch/issue; Facilities grant | PARTIAL → NOT VERIFIED end-to-end |
| AMB Ambulance | `/portal/facilities/modules/AMB` | `AmbulanceWorkspace`; dispatch/trip | `/ambulance/`; `apps.ambulance` | Emergency transport; backend requires Facilities grant | PARTIAL → NOT VERIFIED end-to-end |
| MOR Mortuary | `/portal/facilities/modules/MOR` | `demoWorkspace`; synthetic preview | No frontend API call; backend `apps.mortuary` exists | Demo allowlist only | MOCK ONLY → NOT INTEGRATED |
| POR Patient portal | `/portal/patient/modules/POR` | `PatientPortalWorkspace`; own appointments/reports/bills | `/patients/portal/`; `apps.patients` | Own patient identity; FR-POR scope | PARTIAL → NOT VERIFIED end-to-end |
| TEL Telemedicine | `/portal/doctor/modules/TEL` | `demoWorkspace`; synthetic preview | No frontend API call; backend `apps.telemedicine` exists | Demo allowlist only; provider connection absent | MOCK ONLY → NOT INTEGRATED |
| COM Communication | `/portal/administration/modules/COM` | `NotificationBell` and feed | `/notifications/`; `apps.notifications` | Delivery feed; no template editor | PARTIAL → PARTIAL (UI gap) |
| RUR Rural health | `/portal/reception/modules/RUR` | `demoWorkspace`; synthetic preview | No frontend API call; backend `apps.rural_healthcare` exists | Demo allowlist only | MOCK ONLY → NOT INTEGRATED |
| MRD Medical records dept. | `/portal/medical-records/modules/MRD` | `demoWorkspace`; synthetic preview | No frontend API call; backend `apps.medical_records` exists | Demo allowlist only | MOCK ONLY → NOT INTEGRATED |
| QLT Quality | `/portal/quality/modules/QLT` | `demoWorkspace`; synthetic preview | No frontend API call; backend `apps.quality` exists | Demo allowlist only | MOCK ONLY → NOT INTEGRATED |
| RPT Reporting | `/portal/management/modules/RPT` | `ManagementWorkspace`/demo route | No module API call; backend `apps.reporting` exists | Demo allowlist only; reporting UI not connected | MOCK ONLY → NOT INTEGRATED |
| WEB Public website | `/` and `/public` | Approved public pages | Public website and doctor-directory API | Public, unauthenticated | FROZEN → NOT MODIFIED |
| SYS Audit/backup | `/portal/administration/modules/SYS` | Audit feed | `/audit/`; backup/restore backend APIs exist | Audit permission; backup UI absent | PARTIAL → PARTIAL (UI gap) |

## Action-level test evidence

Frontend component tests: 34 files / 124 tests passed. Backend API/domain suite: see `07_TEST_EXECUTION_REPORT.md` after completion. These tests do not prove every row's browser interaction, database persistence and dependent workspace visibility. Every such path remains NOT VERIFIED unless a named test explicitly exercises it; specific exact endpoint methods/handlers/models/permission tuples should be added from OpenAPI and source on workflow-by-workflow acceptance. Public WEB was frozen and is not modified.
