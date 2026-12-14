# Dashboard integration report

The application exposes 24 authenticated V4 workspace portals plus the public WEB experience. A portal may host several of the 44 functional modules. The full role/workspace registry is in `frontend/src/features/iam/portals.ts` and `backend/apps/iam/constants.py`.

## Dashboard status

| Portal group | Connected capability | Gaps / verification |
|---|---|---|
| Administration (ADM/IAM/COM/SYS) | Settings, IAM, notification feed and audit API screens | Effective action permission list, template UI and backup/restore UI incomplete; browser admin visibility NOT VERIFIED. |
| Reception (PAT/APT/QUE/RUR) | Patient directory/registration, booking, queues | RUR is synthetic. R-12 approvals and cross-workspace flow need live browser acceptance. |
| Doctor (OPD/EMR/RX/TEL) | Encounter queue, encounter-scoped chart, prescriptions | TEL is synthetic; role-by-role action enforcement and refresh synchronization NOT VERIFIED. |
| Emergency, IPD, Nursing, ICU, OT, Maternity | NUR API screen | ER/IPD/BED/ICU/OT/MAT previews remain local; blood-release dependency applies to MAT. |
| Laboratory and Radiology | API worklists, result/report review | Browser workflow and ordering-to-release synchronization NOT VERIFIED. |
| Pharmacy and Blood Bank | Prescription-backed pharmacy queue; blood request API | Dispense/inventory UI incomplete; blood unit-release policies block live unit actions. |
| Billing, Insurance, Finance | BIL/PAY screens; partial FIN; INS/GOV previews | Claims/schemes remain synthetic in UI; finance posting incomplete. |
| HRMS and Supply Chain | HR/ATT/PRL API screens | PRO and INV remain synthetic previews. |
| Facilities | AST/HSK/DIE/CSSD/AMB API screens | MOR synthetic; HSK laundry parity incomplete; AMB requires Facilities grant. |
| Patient Portal | Signed-in patient API workspace | Own-resource scoping exists; end-to-end data, localization and edit acceptance NOT VERIFIED in this run. |
| Medical Records, Quality, Management | MRD/QLT/RPT previews | Local synthetic state; no backend synchronization from current screen. |
| Public Website (WEB) | Approved public experience | Frozen by user instruction; no source modifications are permitted in this task. |

The project defines 16 baseline roles. The presence of a role label, workspace, route guard or demo preview allowlist is not proof of backend RBAC. No dashboard is counted FULLY INTEGRATED without a real-account browser session and a verified API/database workflow. The detailed module inventory and route mapping remain in `docs/frontend/MODULE_IMPLEMENTATION_MATRIX.md` and `MODULE_ROUTE_REGISTER.md`.
