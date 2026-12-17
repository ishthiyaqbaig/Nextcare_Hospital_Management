# Module route register

The protected route pattern is `/portal/{workspace_slug}/modules/{CODE}`. The module code must exist in the registry, belong to that workspace, and the signed-in session must have a matching workspace grant. `/portal/{workspace_slug}/modules` shows only the modules owned by the granted workspace.

| Workspace route | Module codes |
|---|---|
| `/portal/administration/modules` | ADM, IAM, COM, SYS |
| `/portal/reception/modules` | PAT, APT, QUE, RUR |
| `/portal/doctor/modules` | OPD, EMR, RX, TEL |
| `/portal/emergency/modules` | ER |
| `/portal/ipd/modules` | IPD, BED |
| `/portal/nursing/modules` | NUR |
| `/portal/icu/modules` | ICU |
| `/portal/operation-theatre/modules` | OT |
| `/portal/maternity/modules` | MAT |
| `/portal/laboratory/modules` | LAB |
| `/portal/radiology/modules` | RAD |
| `/portal/pharmacy/modules` | PHM |
| `/portal/blood-bank/modules` | BBK |
| `/portal/billing/modules` | BIL, PAY |
| `/portal/insurance/modules` | INS, GOV |
| `/portal/finance/modules` | FIN |
| `/portal/hrms/modules` | HR, ATT, PRL |
| `/portal/supply-chain/modules` | PRO, INV |
| `/portal/facilities/modules` | AST, HSK, DIE, CSSD, AMB, MOR |
| `/portal/patient/modules` | POR |
| `/portal/medical-records/modules` | MRD |
| `/portal/quality/modules` | QLT |
| `/portal/management/modules` | RPT |
| `/portal/public-website/modules/WEB` | WEB (public route) |

Authentication remains at `/login`, `/login/{workspace_slug}`, and `/staff-login`. `/workspace/{slug}` redirects to `/portal/{slug}` for existing deep links. The public landing page is `/` or `/public`; phone callback registration remains `/phone-booking`.

The spec's design register assigns AMB to Emergency. The available ambulance API explicitly requires a Facilities grant, so the implemented route uses `/portal/facilities/modules/AMB` to preserve server-side authorization.
