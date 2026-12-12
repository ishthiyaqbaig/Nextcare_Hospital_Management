# 44-module implementation matrix

`API` means the module opens an existing API-backed feature screen. `Partial` means a live screen is paired with an explicit missing-contract note. `Demo` means synthetic data is stored locally and no hospital API is called. `Public` means a public site screen. Workspace ownership follows the available V4 design register except AMB, which uses the Facilities grant required by the existing backend.

| Code | Functional module | Workspace | Status | Screen(s) / integration |
|---|---|---|---|---|
| ADM | Hospital Administration | administration | API | Hospital settings; department directory |
| IAM | User Management & Access Control | administration | API | User accounts; access review; effective module permissions unavailable |
| PAT | Patient Registration & Management | reception | API | Patient directory; registration |
| APT | Appointment Management | reception | API | Appointment calendar; booking requests |
| QUE | Queue & Token Management | reception | API | Token board; waiting queue |
| OPD | Outpatient Department Management | doctor | API | Consultation queue; visit notes |
| EMR | Electronic Medical Records | doctor | API | Encounter worklist opens the existing encounter-scoped EMR workflow |
| RX | Prescription Management | doctor | API | Prescription review; medication orders |
| ER | Emergency & Casualty Management | emergency | Demo | Triage board; emergency census |
| IPD | Inpatient Department Management | ipd | Demo | Admission board; discharge readiness |
| BED | Ward & Bed Management | ipd | Demo | Bed map; transfer requests; duplicate demo bed identifiers rejected |
| NUR | Nursing Management | nursing | API | Medication schedule; shift handover |
| ICU | Intensive Care Unit Management | icu | Demo | Critical observations; ICU census |
| OT | Operation Theatre Management | operation-theatre | Demo | Surgery schedule; safety checklist |
| MAT | Maternity & Newborn Management | maternity | Demo | Maternal census; newborn register |
| LAB | Laboratory Information System | laboratory | API | Sample tracking; result approval |
| RAD | Radiology Management | radiology | API | Imaging worklist; report review |
| PHM | Pharmacy Management | pharmacy | Partial | Prescription-backed dispensing queue; stock and batch expiry contract is absent |
| BBK | Blood Bank Management | blood-bank | Partial | Blood request API; unit inventory is blocked by policy/API gap |
| BIL | Billing & Invoicing | billing | API | Invoice register; charge review |
| PAY | Payments & Refunds | billing | API | Payment and refund workflows |
| INS | Insurance & TPA Management | insurance | Demo | Claims worklist; TPA review |
| GOV | Government Healthcare Schemes | insurance | Demo | Scheme eligibility; authorization |
| FIN | Finance & Accounting | finance | Partial | Existing collections/refund screens; general ledger, expenses, and reconciliation contract is absent |
| HR | Human Resource Management | hrms | API | Employee directory; onboarding |
| ATT | Attendance & Shift Management | hrms | API | Shift roster; attendance |
| PRL | Payroll Management | hrms | API | Payroll review; pay statements |
| PRO | Procurement Management | supply-chain | Demo | Purchase orders; receiving |
| INV | Inventory Management | supply-chain | Demo | Stock register; reorder queue |
| AST | Asset & Equipment Management | facilities | API | Equipment register; maintenance |
| HSK | Housekeeping & Laundry | facilities | Partial | Housekeeping API; laundry API is absent |
| DIE | Dietary & Kitchen Management | facilities | API | Meal requests; diet orders |
| CSSD | Central Sterile Services Department | facilities | API | Sterilization batches; issue register |
| AMB | Ambulance Management | facilities | API | Dispatch; trip register; API requires Facilities grant |
| MOR | Mortuary Management | facilities | Demo | Mortuary register; release review |
| POR | Patient Portal | patient | API | Signed-in patient's appointments, reports, and bills |
| TEL | Telemedicine Management | doctor | Demo | Teleconsultation schedule; visit requests |
| COM | Communication & Notifications | administration | Partial | Notification delivery feed; template editing is unavailable |
| RUR | Rural Healthcare & Accessibility | reception | Demo | Assisted registration; outreach requests |
| MRD | Medical Records Department | medical-records | Demo | Record requests; disclosure review |
| QLT | Quality & Incident Management | quality | Demo | Incident register; corrective actions |
| RPT | Management Dashboards & Reports | management | Demo | KPI dashboard; report filters |
| WEB | Hospital Website | public-website | Public | Public hospital services and contact pages |
| SYS | Administration, Audit & Backup | administration | Partial | Live audit view; backup status demo because no provider exists |

The current directory and route register are the source of truth for route ownership. Details: [API integration matrix](API_INTEGRATION_MATRIX.md), [backend blockers](BACKEND_INTEGRATION_BLOCKERS.md).
