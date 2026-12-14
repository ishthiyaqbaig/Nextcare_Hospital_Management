# 44-module implementation matrix

This matrix describes frontend connectivity, not backend implementation. `API` means the route opens a live feature screen. `Partial` means one or more requirements-defined workflows/actions remain unconnected or not end-to-end verified. `Backend-only` means no frontend route is exposed. `Public` means a public website screen. Workspace ownership follows the V4 design register except AMB, which uses the Facilities grant required by the backend.

| Code | Functional module | Workspace | Status | Screen(s) / integration |
|---|---|---|---|---|
| ADM | Hospital Administration | administration | API | Hospital settings; department directory |
| IAM | User Management & Access Control | administration | API | User accounts; access review; effective module/action permissions from `/auth/me/` |
| PAT | Patient Registration & Management | reception | API | Patient directory; registration |
| APT | Appointment Management | reception | API | Appointment calendar; booking requests |
| QUE | Queue & Token Management | reception | API | Token board; waiting queue |
| OPD | Outpatient Department Management | doctor | API | Consultation queue; visit notes |
| EMR | Electronic Medical Records | doctor | API | Encounter worklist opens the existing encounter-scoped EMR workflow |
| RX | Prescription Management | doctor | API | Prescription review; medication orders |
| ER | Emergency & Casualty Management | emergency | Partial | Live visits; permission-gated visit registration; triage, assessment and disposition UIs remain |
| IPD | Inpatient Department Management | ipd | Partial | Live admissions; permission-gated admission request; team, bed transfer, discharge and approval workflows remain |
| BED | Ward & Bed Management | ipd | Partial | Live occupancy/beds; configure-bed action; allocation, transfer, release and maintenance workflows remain |
| NUR | Nursing Management | nursing | API | Medication schedule; shift handover |
| ICU | Intensive Care Unit Management | icu | Partial | Live census, stays, flowsheets, notes, escalation and device readings; browser persistence and cross-department verification remain |
| OT | Operation Theatre Management | operation-theatre | Partial | Live surgery schedule/rooms; create surgery action; consent, pre-op, checklist, operative notes and recovery flows remain |
| MAT | Maternity & Newborn Management | maternity | Partial | Live episodes; create episode action; delivery/newborn/postnatal lifecycle remains; BBK issue remains policy-gated |
| LAB | Laboratory Information System | laboratory | API | Sample tracking; result approval |
| RAD | Radiology Management | radiology | API | Imaging worklist; report review |
| PHM | Pharmacy Management | pharmacy | Partial | Live finalized prescription queue, FEFO dispense request and issue history; returns and downstream verification remain |
| BBK | Blood Bank Management | blood-bank | Partial | Blood request API; unit inventory is blocked by policy/API gap |
| BIL | Billing & Invoicing | billing | API | Invoice register; charge review |
| PAY | Payments & Refunds | billing | API | Payment and refund workflows |
| INS | Insurance & TPA Management | insurance | Partial | Live claims/pre-authorization and detail reads; claim submit/review lifecycle remains |
| GOV | Government Healthcare Schemes | insurance | Partial | Live schemes/beneficiaries/authorizations/claims; unverified beneficiary create; eligibility/external response and review remain |
| FIN | Finance & Accounting | finance | Partial | Collections/refunds connected; posting UI is not connected; expenses are unavailable |
| HR | Human Resource Management | hrms | API | Employee directory; onboarding |
| ATT | Attendance & Shift Management | hrms | API | Shift roster; attendance |
| PRL | Payroll Management | hrms | API | Payroll review; pay statements |
| PRO | Procurement Management | supply-chain | Partial | Live suppliers/requisitions/orders/receipts; create requisition; approval/RFQ/PO/receipt/AP lifecycle remains |
| INV | Inventory Management | supply-chain | Partial | Live items/batches/requests/movements; submit stock request; issue/transfer/return/adjustment lifecycle remains |
| AST | Asset & Equipment Management | facilities | API | Equipment register; maintenance |
| HSK | Housekeeping & Laundry | facilities | Partial | Housekeeping and laundry batch APIs exist; complete UI lifecycle and browser persistence remain |
| DIE | Dietary & Kitchen Management | facilities | API | Meal requests; diet orders |
| CSSD | Central Sterile Services Department | facilities | API | Sterilization batches; issue register |
| AMB | Ambulance Management | facilities | API | Dispatch; trip register; API requires Facilities grant |
| MOR | Mortuary Management | facilities | Backend-only | Backend module retained; no frontend route exposed |
| POR | Patient Portal | patient | API | Signed-in patient's appointments, reports, and bills |
| TEL | Telemedicine Management | doctor | Partial | Live availability, consents, sessions/history and permission-gated booking request; external provider session remains fail-closed |
| COM | Communication & Notifications | administration | Partial | Notification delivery feed; template editing is unavailable |
| RUR | Rural Healthcare & Accessibility | reception | Partial | Live camps/referrals/concessions; schedule camp action; assisted registration and referral lifecycle remain |
| MRD | Medical Records Department | medical-records | Partial | Live record index/requests/audit; create record access request; identity verification/release/upload flows remain |
| QLT | Quality & Incident Management | quality | Partial | Live categories/incidents/grievances/infections/CAPA/indicators; report incident action; investigation/closure workflows remain |
| RPT | Management Dashboards & Reports | management | Partial | Live role-scoped aggregate report route; filters/exports and Management root tabs remain |
| WEB | Hospital Website | public-website | Public | Public hospital services and contact pages |
| SYS | Administration, Audit & Backup | administration | Partial | Audit view connected; backup/restore APIs exist but frontend operations are not connected |

The current directory and route register are the source of truth for route ownership. Details: [API integration matrix](API_INTEGRATION_MATRIX.md), [backend blockers](BACKEND_INTEGRATION_BLOCKERS.md).
