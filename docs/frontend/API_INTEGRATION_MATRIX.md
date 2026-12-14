# API integration matrix

The shared API client uses `/api/v1` by default and credentials include the session cookie. Real screens keep calling their existing feature wrappers; the module router has no generic fallback API and does not convert request errors into demo rows.

| Modules | Frontend feature wrapper / path family | Backend evidence in this branch |
|---|---|---|
| ADM, IAM | administration, IAM, audit; `/administration/`, `/auth/`, `/audit/` | `administration`, `iam`, `audit` apps; `GET /auth/workspaces/`, `POST /auth/workspaces/select/` |
| PAT | patients; `/patients/` | `patients` app |
| APT | appointments; `/appointments/` | `appointments` app; public doctor directory at `/appointments/public-doctors/` |
| QUE | queue; `/queue/` | `opd` app exposes queue routes |
| OPD | opd; `/opd/` | `opd` app |
| EMR | emr; `/emr/` | `emr` app; encounter scope is enforced by the API |
| RX | prescriptions; `/prescriptions/` | `prescriptions` app |
| PHM | prescription-backed pharmacy queue; `/prescriptions/` | Backend dispense and inventory batch operations exist; frontend dispensing workflow is not connected |
| NUR | nursing; `/nursing/` | `nursing` app |
| LAB | diagnostics; `/laboratory/` | `laboratory` app |
| RAD | radiology and EMR report APIs; `/radiology/`, `/emr/` | `radiology`, `emr` apps |
| BBK | blood-bank; `/blood-bank/` | `blood_bank` app; unit release remains policy-gated |
| BIL | billing; `/billing/` | `billing` app |
| PAY | payments; `/payments/` and billing payment resources | `payments`, `billing` apps |
| FIN | current collections/refund screen; `/payments/` | Configurable posting APIs exist; journal/settlement UI is not connected and expenses have no live screen contract |
| HR | hr; `/hr/` | `hr` app |
| ATT | attendance; `/attendance/` | `attendance` app; R-12 operation checks |
| PRL | payroll; `/payroll/` | `payroll` app |
| AST | assets; `/assets/` | `assets` app |
| HSK | housekeeping; `/housekeeping/` | `housekeeping` app; linen collection/distribution endpoints exist, laundry workflow parity is incomplete |
| DIE | dietary; `/dietary/` | `dietary` app |
| CSSD | cssd; `/cssd/` | `cssd` app |
| AMB | ambulance; `/ambulance/` | `ambulance` app, scoped to Facilities workspace |
| POR | patient portal; `/patients/portal/` | `patients` app and authenticated patient grant |
| COM | notifications; `/notifications/` | `notifications` app; current screen is delivery feed only |
| WEB | public website and `/appointments/public-doctors/` | public directory API; website administration is absent |
| ER, IPD, BED, ICU, OT, MAT, INS, GOV, PRO, INV, MOR, TEL, RUR, MRD, QLT, RPT | No API call from the module dashboard | Backend APIs exist; current module dashboards remain isolated synthetic previews |
| SYS | administration audit API; backup/restore APIs exist | Audit feed is connected; backup and isolated restore UI is not connected |

Endpoint family names above are resource prefixes, not an exhaustive action inventory. The feature API wrappers and backend route declarations remain authoritative for exact parameters and operations. See [backend integration blockers](BACKEND_INTEGRATION_BLOCKERS.md).
