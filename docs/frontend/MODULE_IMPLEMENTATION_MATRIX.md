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
| ER | Emergency & Casualty Management | emergency | Partial | Live visits; registration, triage, clinician assessment, observation-bed assignment and guarded disposition; STAT orders and reconciliation remain |
| IPD | Inpatient Department Management | ipd | Partial | Live admissions; create request, progress notes, linked orders, guarded clean-bed transfer and discharge actions; team approvals remain |
| BED | Ward & Bed Management | ipd | Partial | Live occupancy/beds; reservation, allocation, cancellation, release and version-checked cleaning/isolation/maintenance transitions |
| NUR | Nursing Management | nursing | API | Medication schedule; shift handover |
| ICU | Intensive Care Unit Management | icu | Partial | Live census, stays, flowsheets, notes, escalation and device readings; browser persistence and cross-department verification remain |
| OT | Operation Theatre Management | operation-theatre | Partial | Live schedule/rooms; consent, pre-op, CSSD/WHO gates, guarded start, anaesthesia and operative note; PACU completion, observations and ward/day-care disposition; broader lifecycle remains |
| MAT | Maternity & Newborn Management | maternity | Partial | Live episodes; delivery outcome capture; newborn/postnatal lifecycle remains; BBK release remains policy-gated |
| LAB | Laboratory Information System | laboratory | API | Sample tracking; result approval |
| RAD | Radiology Management | radiology | API | Imaging worklist; report review |
| PHM | Pharmacy Management | pharmacy | Partial | Live finalized prescription queue, FEFO dispense request, issue history and billing outbox handoff; returns and downstream verification remain |
| BBK | Blood Bank Management | blood-bank | Partial | Blood request API; unit inventory is blocked by policy/API gap |
| BIL | Billing & Invoicing | billing | API | Invoice register; charge review |
| PAY | Payments & Refunds | billing | API | Payment and refund workflows |
| INS | Insurance & TPA Management | insurance | Partial | Live claims/pre-authorization and detail reads; guarded claim and pre-authorization lifecycle actions; payer transmission remains disabled |
| GOV | Government Healthcare Schemes | insurance | Partial | Live schemes/beneficiaries/authorizations/claims; local authorization decisions; eligibility/external response remain disabled |
| FIN | Finance & Accounting | finance | Partial | Collections/refunds; balanced journal draft and guarded posting; settlement mappings, expenses and ledger drilldown remain |
| HR | Human Resource Management | hrms | API | Employee directory; onboarding |
| ATT | Attendance & Shift Management | hrms | API | Shift roster; attendance |
| PRL | Payroll Management | hrms | API | Payroll review; pay statements |
| PRO | Procurement Management | supply-chain | Partial | Live suppliers/requisitions/orders/receipts; create/submit requisition and submit/approve orders; RFQ/receipt/AP lifecycle remains |
| INV | Inventory Management | supply-chain | Partial | Live items/batches/requests/movements; submit/reject requests and issue with idempotency; transfer/return/adjustment lifecycle remains |
| AST | Asset & Equipment Management | facilities | API | Equipment register; maintenance |
| HSK | Housekeeping & Laundry | facilities | Partial | Dirty linen collection, batch sort/inspection/clean approval and clean-linen distribution; record persistence needs browser verification |
| DIE | Dietary & Kitchen Management | facilities | API | Meal requests; diet orders |
| CSSD | Central Sterile Services Department | facilities | API | Sterilization batches; issue register |
| AMB | Ambulance Management | facilities | API | Dispatch; trip register; API requires Facilities grant |
| MOR | Mortuary Management | facilities | Backend-only | Backend module retained; no frontend route exposed |
| POR | Patient Portal | patient | API | Signed-in patient's appointments, reports, and bills |
| TEL | Telemedicine Management | doctor | Partial | Live availability, consent, sessions/history and booking request/approval; external provider session remains fail-closed |
| COM | Communication & Notifications | administration | Partial | Notification delivery feed; template editing is unavailable |
| RUR | Rural Healthcare & Accessibility | reception | Partial | Live camps/referrals/concessions; schedule camp action; assisted registration and referral lifecycle remain |
| MRD | Medical Records Department | medical-records | Partial | Live record index/requests/audit; create/decide/release access requests with identity and authority checks; document upload remains |
| QLT | Quality & Incident Management | quality | Partial | Live quality feeds; report incident, assign investigator, investigate and request closure; CAPA verification and downstream workflows remain |
| RPT | Management Dashboards & Reports | management | Partial | Live role-scoped aggregate reports; Management root tabs consume the same endpoint; date filters/exports and downstream acceptance remain |
| WEB | Hospital Website | public-website | Public | Public hospital services and contact pages |
| SYS | Administration, Audit & Backup | administration | Partial | Audit view connected; backup/restore APIs exist but frontend operations are not connected |

The current directory and route register are the source of truth for route ownership. Latest acceptance evidence (15 Dec 2026): frontend regression **150/150 passed**, all 16 role dashboard smoke checks passed with explicit API fixtures, isolated API login/role checks passed **16/16**, and the frontend production build passed. The browser fixture checks do not establish live database persistence; the 429/429 backend run is reused because backend source is unchanged. No module is classified as fully integrated from these checks. Details: [API integration matrix](API_INTEGRATION_MATRIX.md), [backend blockers](BACKEND_INTEGRATION_BLOCKERS.md), [integration acceptance matrix](../integration/FRONTEND_BACKEND_INTEGRATION_MATRIX.md).
