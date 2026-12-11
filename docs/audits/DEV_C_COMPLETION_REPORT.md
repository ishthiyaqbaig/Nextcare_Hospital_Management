# Developer C completion status

## Verification update — 11 December 2026

### Shared routing correction

The shipped `frontend/src/app/App.tsx` had been replaced by a standalone public-care/login shell. It did not mount the canonical `BrowserRouter`, `AuthProvider`, `WorkspaceView`, shared API client, or protected portal routes; therefore the Laboratory integration was compiled but unreachable in the live application.

Commit `b075054` restores one canonical application tree. A follow-up routing correction restores the public hospital homepage at `/`, keeps a compatibility redirect from `/public`, places the internal workspace gateway at `/gateway`, and retains portal sign-in (`/login/:slug`), authorized workspaces (`/portal/:slug`), and phone booking. It retains the shared API client and avoids nested routers/providers. The necessary `PhoneBooking` generic was corrected after restoring the canonical typed request helper.

The routing regression suite now verifies the public homepage, explicit internal gateway, unauthenticated protected-route redirect to the matching portal login, and `/public` compatibility redirect (4/4 passing). A live Chrome session against the Vite server also redirected `/portal/laboratory` to `/login/laboratory` and rendered the centralized, server-backed Laboratory sign-in screen.

### Backend integration investigation

The initially observed failure was reproduced only when pytest was run with `DJANGO_SETTINGS_MODULE=config.settings.local`:

```
apps/integration/tests.py::test_missing_tariff_reconciliation_replay_and_conflict_preserved
assert outbox.status == OutboxStatus.DEAD
E AssertionError: assert 'pending' == OutboxStatus.DEAD
```

That command bypassed `backend/pytest.ini`, which specifies `config.settings.test`; local settings do not enable `CELERY_TASK_ALWAYS_EAGER`. The test deliberately relies on eager post-commit dispatch. Under the configured test settings and isolated PostgreSQL service, the integration file passes 6/6 in 19.27 seconds. This is a test-runner configuration/environment error, not a Developer C, Laboratory, or shared implementation defect. No production behavior or assertion was weakened.

### Automated evidence

| Check | Result |
|---|---|
| Django system check, migration consistency, Ruff | Previously passed on isolated infrastructure; no related source change after that execution |
| Relevant backend integration suite | `apps/integration/tests.py`: 6 passed |
| Complete backend regression | 196 passed in 448.42 seconds using `config.settings.test` |
| Routing + Developer C frontend tests | 6 files, 18 passed: App 3, Diagnostics 6, Radiology EMR report 1, Prescription 6, Pharmacy 1, Blood Bank 1 |
| Complete frontend regression | 28 files, 100 tests passed |
| ESLint | 0 errors, 7 existing warnings (Fast Refresh in `App.tsx`, `PublicCare.tsx`, `ThemeProvider.tsx`; four Diagnostics hook-dependency warnings) |
| TypeScript/production build | passed; 1,682 modules transformed; existing >500 kB bundle-size warning |

### Browser and live-service evidence

The ASGI backend on `127.0.0.1:8000` and Vite frontend on `127.0.0.1:5173` were started against the existing isolated PostgreSQL and Redis services. Synthetic verification accounts were prepared only in that isolated database.

| Scenario | Status | Evidence / limitation |
|---|---|---|
| DC-001 Laboratory protected route and sign-in | PASS | Live `/portal/laboratory` redirected to `/login/laboratory`; portal-specific IAM sign-in page visible. |
| DC-002–DC-007 Laboratory order/result/EMR/patient-report lifecycle | BLOCKED | Browser account entry was interrupted by manual input detection in the shared Chrome window; not represented as passed. Targeted component coverage remains 6/6. |
| DC-008 Radiology protected workspace | BLOCKED | Requires resumed browser session; EMR radiology report display/download error coverage passed 1/1. |
| DC-009–DC-011 Radiology request/release/EMR/portal lifecycle | BLOCKED | Requires resumed browser session and PACS/document attachment acceptance. |
| DC-012–DC-013 Doctor prescription draft/finalization | BLOCKED | Requires resumed browser session; prescription interaction coverage passed 6/6. |
| DC-014–DC-016 Pharmacy review/unavailable inventory | BLOCKED | Requires resumed browser session; queue safe-state test passed 1/1. FR-INV remains external. |
| DC-017–DC-019 Blood Bank workspace/request/duplicate prevention | BLOCKED | Requires resumed browser session; request UI test passed 1/1. Clinical policy boundary remains. |
| DC-020–DC-021 Patient prescription/document access | BLOCKED | Requires resumed browser session. |
| DC-022 Unauthorized workspace access | PASS (route-level) | Unauthenticated direct workspace navigation was rejected and routed to portal login. Grant-level negative browser check remains blocked. |
| DC-023–DC-024 Cross-hospital/cross-patient isolation | BLOCKED | Requires resumed browser session and dedicated synthetic records. |
| DC-025 Protected-route refresh | BLOCKED | Requires resumed authenticated browser session. |
| DC-026 Logout | BLOCKED | Requires resumed authenticated browser session. |

## Final module classification matrix

| Module | Implemented Requirements | Automated Verification | Browser Verification | Remaining Blockers | Final Status |
|---|---|---|---|---|---|
| FR-LAB | Authorized lifecycle workspace navigation and implemented diagnostics UI | Diagnostics 6/6; protected routing 3/3 | Protected route/login PASS; lifecycle blocked by interrupted shared browser session | Complete live lifecycle/EMR/portal evidence | IMPLEMENTED_PENDING_VERIFICATION |
| FR-RAD | Existing imaging workspace, report lifecycle and EMR display | Radiology EMR report 1/1 | Not completed | PACS/document attachment acceptance; browser lifecycle evidence | IMPLEMENTED_PENDING_VERIFICATION |
| FR-RX | Canonical prescribing and pharmacist handoff | Prescription 6/6 | Not completed | Browser/portal evidence; FR-INV fulfillment contract | IMPLEMENTED_PENDING_VERIFICATION |
| FR-PHM | Finalized-prescription review queue and safe unavailable-stock behavior | Pharmacy 1/1 | Not completed | Canonical FR-INV allocation, issue, return and billing contracts | PARTIAL_EXTERNAL_DEPENDENCY_BLOCKED |
| FR-BBK | Audited OPD request intake and hospital-scoped queue | Blood request UI 1/1 | Not completed | Approved transfusion governance, custody, screening, quarantine and release contracts | PARTIAL_CLINICAL_POLICY_BLOCKED |

No inventory stock, dispensing transaction, blood-unit, screening, compatibility, or transfusion decision logic was fabricated. See `DEV_C_INVENTORY_INTEGRATION_REQUIREMENTS.md` and `DEV_C_BLOOD_BANK_POLICY_DECISIONS.md` for the preserved dependency and policy boundaries.

## Merge assessment

The shared routing blocker is corrected and the backend regression is resolved as a runner-configuration issue. The branch is **not yet recommended as merge-ready**: live authenticated workflow, authorization/isolation, refresh, and logout evidence remains incomplete after shared-browser manual-input interruption. The earlier three stashes remain preserved and no unrelated module was modified.
