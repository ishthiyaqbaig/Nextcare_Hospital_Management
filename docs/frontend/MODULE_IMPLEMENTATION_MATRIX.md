# 44-module implementation matrix

This matrix describes frontend connectivity, not backend implementation. `API` means the route opens an API-backed feature screen. `Partial` means a live screen has an explicit unconnected workflow. `Demo` means the route still opens a local synthetic preview even though the consolidated backend APIs exist. `Public` means a public website screen. Workspace ownership follows the V4 design register except AMB, which uses the Facilities grant required by the backend.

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
| ER | Emergency & Casualty Management | emergency | Demo | Synthetic preview; backend API is not connected |
| IPD | Inpatient Department Management | ipd | Demo | Synthetic preview; backend API is not connected |
| BED | Ward & Bed Management | ipd | Demo | Synthetic preview; backend API is not connected |
| NUR | Nursing Management | nursing | API | Medication schedule; shift handover |
| ICU | Intensive Care Unit Management | icu | Demo | Synthetic preview; backend API is not connected |
| OT | Operation Theatre Management | operation-theatre | Demo | Synthetic preview; backend API is not connected |
| MAT | Maternity & Newborn Management | maternity | Demo | Synthetic preview; backend API is not connected; BBK issue remains policy-gated |
| LAB | Laboratory Information System | laboratory | API | Sample tracking; result approval |
| RAD | Radiology Management | radiology | API | Imaging worklist; report review |
| PHM | Pharmacy Management | pharmacy | Partial | Prescription queue connected; backend dispensing/inventory operations remain unconnected in the frontend |
| BBK | Blood Bank Management | blood-bank | Partial | Blood request API; unit inventory is blocked by policy/API gap |
| BIL | Billing & Invoicing | billing | API | Invoice register; charge review |
| PAY | Payments & Refunds | billing | API | Payment and refund workflows |
| INS | Insurance & TPA Management | insurance | Demo | Synthetic preview; backend claims API is not connected |
| GOV | Government Healthcare Schemes | insurance | Demo | Synthetic preview; backend scheme APIs are not connected |
| FIN | Finance & Accounting | finance | Partial | Collections/refunds connected; posting UI is not connected; expenses are unavailable |
| HR | Human Resource Management | hrms | API | Employee directory; onboarding |
| ATT | Attendance & Shift Management | hrms | API | Shift roster; attendance |
| PRL | Payroll Management | hrms | API | Payroll review; pay statements |
| PRO | Procurement Management | supply-chain | Demo | Synthetic preview; backend procurement/AP APIs are not connected |
| INV | Inventory Management | supply-chain | Demo | Synthetic preview; backend inventory APIs are not connected |
| AST | Asset & Equipment Management | facilities | API | Equipment register; maintenance |
| HSK | Housekeeping & Laundry | facilities | Partial | Housekeeping API; laundry API is absent |
| DIE | Dietary & Kitchen Management | facilities | API | Meal requests; diet orders |
| CSSD | Central Sterile Services Department | facilities | API | Sterilization batches; issue register |
| AMB | Ambulance Management | facilities | API | Dispatch; trip register; API requires Facilities grant |
| MOR | Mortuary Management | facilities | Demo | Synthetic preview; backend mortuary API is not connected |
| POR | Patient Portal | patient | API | Signed-in patient's appointments, reports, and bills |
| TEL | Telemedicine Management | doctor | Demo | Synthetic preview; backend telemedicine API is not connected |
| COM | Communication & Notifications | administration | Partial | Notification delivery feed; template editing is unavailable |
| RUR | Rural Healthcare & Accessibility | reception | Demo | Synthetic preview; backend rural healthcare API is not connected |
| MRD | Medical Records Department | medical-records | Demo | Synthetic preview; backend MRD API is not connected |
| QLT | Quality & Incident Management | quality | Demo | Synthetic preview; backend incident/CAPA APIs are not connected |
| RPT | Management Dashboards & Reports | management | Demo | Synthetic preview; backend reporting API is not connected |
| WEB | Hospital Website | public-website | Public | Public hospital services and contact pages |
| SYS | Administration, Audit & Backup | administration | Partial | Audit view connected; backup/restore APIs exist but frontend operations are not connected |

The current directory and route register are the source of truth for route ownership. Details: [API integration matrix](API_INTEGRATION_MATRIX.md), [backend blockers](BACKEND_INTEGRATION_BLOCKERS.md).
