# FR-ATT: Attendance and Shift Management

## Delivery summary

FR-ATT is integrated into the HRMS Attendance tab. The module records and filters employee attendance, retains correction history, manages shift definitions and effective-date assignments, shows department schedules, and exports monthly or date-range reports as JSON or CSV.

Employee, department, and employment data come from FR-HR. Attendance on approved leave dates is checked against FR-HR leave records. Reports show approved leave records separately so the application does not infer working-day totals from calendar date ranges.

## Requirements and business-rule gaps

The task brief is present, but the repository does not contain the referenced canonical FRD or a detailed FR-ATT §34 workflow. The following product decisions therefore remain for the project owner:

- Weekly/rotating roster patterns, minimum rest periods, staffing levels, and the scheduling horizon are unspecified. Current assignments use a start date and optional end date; an employee may have only one active overlapping assignment unless it is explicitly reassigned.
- Automatic absence generation, holidays, week-offs, and the authoritative status/category list are unspecified. Attendance is recorded explicitly using the statuses retained by the attendance draft.
- Grace periods, break deductions, overtime calculations, and geofence policy need confirmation. The existing configurable fields and optional geofenced check-in API remain; geofencing is disabled unless configured.
- The seeded IAM contract grants FR-ATT permissions to the hospital-scoped HR Manager role (`R-12`) in the HRMS workspace. Self-service employee access and department-scoped manager permissions are not defined, so the UI/API do not grant them.
- FR-HR owns leave records. FR-ATT reads only records whose HR status is `approved`. HR's existing API does not expose a separate designated-approver workflow contract; FR-ATT does not create or approve leave requests. If the hospital requires approval routing, FR-HR must define that workflow.
- Approved leave records have no historical department snapshot; report department filters use the employee's current FR-HR department.

These points should be resolved against the canonical requirements before production policy sign-off.

## Data model

FR-ATT adds these PostgreSQL tables:

| Model | Purpose |
| --- | --- |
| `ShiftDefinition` | Named shift times, department, grace/break minutes, and standard hours. |
| `ShiftAssignment` | Effective-date employee, shift, and department assignment history. |
| `HolidayCalendar` | Dated hospital/public/restricted holiday entries. |
| `AttendanceRecord` | One record per HR employee and attendance date, with status and check-in/out details. |
| `AttendanceCorrection` | Appendable request/review history with the pre-change snapshot. |

Migration `0001_initial` creates the module tables. Migration `0002` removes the draft duplicate leave-request table and adds database constraints for shift time ordering, assignment date ordering, and one pending correction per attendance record. Other constraints include unique shift codes and one attendance record per employee/date. Attendance and shift assignment history cannot be hard-deleted through their models.

## API

All endpoints use the existing authenticated API envelope, HRMS workspace grant, `PortalPermission`, and audit events. The required role is `R-12`; permissions are checked per operation.

| Endpoint | Methods | Permission | Purpose |
| --- | --- | --- | --- |
| `/api/v1/attendance/overview/` | GET | attendance:view | Dashboard totals and pending corrections. |
| `/api/v1/attendance/shifts/` | GET, POST | shift:view, shift:configure | List and create shift definitions. |
| `/api/v1/attendance/shifts/{id}/` | GET, PATCH | shift:view, shift:configure | View and update a shift. |
| `/api/v1/attendance/shift-assignments/` | GET, POST | shift_assignment:view, shift_assignment:create | Filter or create effective-date assignments. |
| `/api/v1/attendance/shift-assignments/{id}/cancel/` | POST | shift_assignment:cancel | Cancel while retaining assignment history. |
| `/api/v1/attendance/holidays/` | GET, POST | attendance:view, shift:configure | List and add holiday entries. |
| `/api/v1/attendance/records/` | GET, POST | attendance:view, attendance:create | Search, filter, page, or record attendance. |
| `/api/v1/attendance/records/check-in/` | POST | attendance:create | Optional configured geofence check-in. |
| `/api/v1/attendance/records/{id}/check-out/` | POST | attendance:update | Record check-out and configured work-time totals. |
| `/api/v1/attendance/records/{id}/request-correction/` | POST | attendance:update | Submit a correction request. |
| `/api/v1/attendance/corrections/` | GET | attendance:view | List correction requests. |
| `/api/v1/attendance/corrections/{id}/review/` | POST | attendance:approve | Approve/reject; the requester cannot self-approve. |
| `/api/v1/attendance/reports/monthly/` | GET | report:view | Employee/department/status summary, approved HR leave details, JSON or CSV. |

The OpenAPI contract is regenerated in `contracts/openapi/nextcare-v1.yaml`. No FR-ATT leave-request endpoints are exposed.

## Frontend

The HRMS Attendance tab now renders the FR-ATT workspace with:

- Dashboard totals and paginated, searchable attendance history.
- Attendance entry and correction request/review forms.
- Shift create/edit, employee assignment, cancellation, and date/department schedule views.
- Employee, department, status, and month report filters with CSV export.
- Loading, empty, error, and success states, plus confirmation for record/review/cancel actions.

The screen calls FR-ATT APIs and uses the existing HR employee and department APIs; it does not use mock data in the product flow.

## Setup and verification commands

Follow the repository's Windows prerequisites: configure `.env` from `.env.example`, provision PostgreSQL and Redis, and use the checked-in virtual environment or create one from `backend/requirements.lock`.

```powershell
cd C:\Users\black\Documents\Nextcare_Hospital_Management\backend
$env:DJANGO_SETTINGS_MODULE = "config.settings.local"
..\.venv\Scripts\python.exe manage.py check --database default
..\.venv\Scripts\python.exe manage.py migrate
..\.venv\Scripts\python.exe manage.py seed_demo
..\.venv\Scripts\python.exe manage.py spectacular --validate --fail-on-warn --file NUL
..\.venv\Scripts\python.exe -m pytest apps/attendance --reuse-db -q
```

```powershell
cd C:\Users\black\Documents\Nextcare_Hospital_Management\frontend
npm ci
npm test
npm run lint
npm run build
npm run dev
```

## Verification results for this change

- Frontend: all 17 Vitest files passed (79 tests); TypeScript no-emit check passed; ESLint passed; Vite production build passed. The build reports the repository's existing large JavaScript chunk warning.
- Backend: Django system check, `makemigrations --check --dry-run`, `ruff check`, and drf-spectacular validation passed.
- Backend tests: attempted with `--reuse-db`, but all three attendance tests stopped during database setup. PostgreSQL rejected the connection because `POSTGRES_PASSWORD` is unset and this workspace has no `.env`; no test assertions ran.
- Migrations were generated and included; this environment did not apply them to a database.
