# Test execution report

## Environment

- Worktree: `C:\Users\ishth\.codex\worktrees\full-stack-integration\Nextcare`
- Branch under development: `codex/full-stack-integration`, targeting `integration/full-stack-44-modules`. Latest implementation checkpoint: `1b6f047fe82c7b288b7e13cdc61a3f38b45800d3` on `integration/full-stack-44-modules`. GitHub CLI authentication for `ishthiyaqbaig` and target branch connectivity were verified on 15 Dec 2026. This continuation adds scoped linked-record selectors to the operational workspace and records live role acceptance and cross-department persistence.
- Existing isolated Compose project: `nextcare-codex-integration`; existing `api-web`, PostgreSQL and Redis services reused. The `api-web` image and same service were rebuilt in place; no additional service/container was added.
- PostgreSQL inventory after verification: `nextcare_dev` and standard `postgres`. A temporary `test_nextcare_dev` was created and removed for pytest. The application `nextcare_dev` had no application tables before repository migrations and was not used for destructive test execution; it is not the user's local `D:\Nextcare` database.
- Synthetic seeding used `seed_demo --skip-public-website`. Website page and settings tables remain empty. Existing seeded-account passwords are preserved by default; transient E2E credentials were set only for synthetic users inside the isolated database and were not printed or committed.

## Results

### Current continuation (15 Dec 2026)

| Command / flow | Result |
|---|---|
| `npm test -- --run` | **36 files, 155 passed / 0 failed** after selector changes. Serial Vitest execution avoids the former parallel-only timeout/race failures. jsdom emitted non-failing unsupported-navigation notices. |
| `npm test -- --run src/features/modules/ModuleDashboards.test.tsx` | **24/24 passed** after adding scoped linked-record choices and updating bed, inpatient-transfer and inventory action tests. |
| `npm run test:e2e -- e2e/all-role-acceptance.spec.ts --workers=1` with `NEXTCARE_E2E_ROLE_MOCK=1` | **17 passed** in the final run: 16 role-specific login/dashboard smoke checks and patient denial for OT; HRMS fixture now returns its contracted overview object. These use per-page API fixtures and do not claim live browser-to-database acceptance. |
| Isolated role login verification | Rotated passwords for the 16 synthetic R-01–R-16 accounts only in `test_nextcare_dev`; Django API client login plus `/auth/me/` role/workspace verification **16/16 passed**. Password was generated transiently and not recorded. |
| `npm run build` | **Passed** (`tsc -b`, Vite build). Existing >500 kB chunk warning remains; largest JS output 1,426.47 kB (356.72 kB gzip). |
| `docker compose -f docker-compose.yml -p nextcare-codex-integration exec -T api-web pytest --ds=config.settings.test --reuse-db --durations=10` | **429 passed, 0 failed** in 1,630.54s. Used the existing PostgreSQL container and temporary `test_nextcare_dev` only. After the run, the temporary DB was dropped; a read-only query verified that only `nextcare_dev` remains. |
| `npm run lint` | **Passed with 0 errors and 6 existing warnings** in unchanged PublicCare, DiagnosticsWorkspace and ThemeProvider files. |
| Live 16-role browser acceptance | **17/17 passed** against the real Vite frontend, temporary Django API process, and isolated `test_nextcare_dev`: all R-01–R-16 login/workspace/role/permission resolutions, plus patient denial for OT. Django reported both configured and connected database as `test_nextcare_dev`. Vite logged non-failing WebSocket proxy resets when pages closed. |
| Live cross-department persistence | **1/1 passed**: Reception registered a synthetic patient without contact details, discovered an available schedule, booked an appointment, then Doctor authenticated in a separate browser context and read the same patient-linked appointment after page reload. The workflow wrote only to `test_nextcare_dev`; the 16-role permissions were not changed. |
| Live auth/audit/reporting browser acceptance | **5/5 passed**: unauthenticated route denial; login, workspace restoration and logout; cross-context login timestamp and audit persistence; live Insurance claim/preauthorization reads; Management RPT aggregate access without patient drilldown. |
| Temporary database cleanup | Dropped `test_nextcare_dev` from the existing PostgreSQL container after live acceptance. Read-only inventory verified only `nextcare_dev` and `postgres` remain. The temporary API process, loopback bridge and exact TEMP artifacts were stopped/removed. The regular `nextcare_dev` received no test writes. |
| Push and CI | The 550ffa7 run (49486050789) exposed an unused E2E helper type parameter in frontend lint; fixed in 741c895. Commit `1b6f047` is pushed to `integration/full-stack-44-modules`; GitHub Actions run [49487985107](https://github.com/ishthiyaqbaig/Nextcare_Hospital_Management/actions/runs/49487985107) has passed frontend lint/typecheck, Vitest and production build, plus register/docs validation. Its PostgreSQL-backed backend suite also passed: 429 tests passed. |
| Public website | No public website source or content changed. |

### Earlier verified results

| Command / flow | Result |
|---|---|
| `npm test -- --no-file-parallelism --maxWorkers=1` | **36 files passed, 133 tests passed** after adding Pharmacy dispense workflow coverage. Duration 143.57s. jsdom emitted non-failing “navigation not implemented” messages from existing tests. |
| `npm run build` | Passed after adding OT PACU completion, observation and discharge workflows (`tsc -b` and Vite build). Existing large-chunk warning remains; largest JS bundle is about 1.40 MB. |
| `npm test -- --run src/features/modules/ModuleDashboards.test.tsx src/features/modules/moduleRegistry.test.ts` | **2 files, 28 tests passed** after adding OT procedure completion to PACU, recovery observations and discharge disposition. Tests assert request payloads and start/completion idempotency; other OT tests cover consent/CSSD checks, anaesthesia and operative-note submission. Existing tests cover ER triage, GOV decisions, MRD review, IPD discharge, bed transitions, QLT incident review, INV requisition issue and MAT delivery. These component tests do not prove database persistence or cross-department synchronization. |
| `npm run lint` | Passed with 0 errors and 6 warnings. Warnings are in unchanged `PublicCare.tsx`, diagnostics hook dependencies, and `ThemeProvider`; no public source was changed. |
| `npm audit --audit-level=moderate` | **0 vulnerabilities** after updating the frontend test dependencies. |
| `npm run test:e2e` with synthetic account env | **5 browser tests passed** against the current worktree (31.6s): unauthenticated ICU-route protection; real unified login, workspace selection and logout; separate admin context verifies last login time, `auth.login` audit event, timestamp stability after invalid password and refresh persistence; synthetic billing user opens Insurance and reads live claims/pre-authorization APIs; administrator opens RPT, reads the role-scoped aggregate dashboard and does not call patient drilldown. Pharmacy dispense is covered by component tests, not this browser suite. |
| `docker compose -f docker-compose.yml -p nextcare-codex-integration exec -T api-web pytest --ds=config.settings.test apps/icu/tests.py::test_icu_admission_from_ipd_and_er_bed_occupancy_and_constraints apps/integration/test_clinical_handoffs.py::test_ipd_discharge_emits_valid_bed_cleaning_request -vv` | **2 passed** in 215.92s in the isolated test database. |
| `docker compose -f docker-compose.yml -p nextcare-codex-integration exec -T api-web pytest --ds=config.settings.test --reuse-db apps/website/tests.py::test_seed_demo_can_preserve_frozen_public_website -vv` | **1 passed** in 190.85s after adding the missing `preserve_existing_permissions` command option. The option is compatible with `call_command`; permission preservation remains the default and cannot be disabled. |
| `docker compose -f docker-compose.yml -p nextcare-codex-integration exec -T api-web pytest --ds=config.settings.test --reuse-db --durations=10` | **429 passed, 0 failed** in 1248.16s (20:48). The first complete run exposed the missing seed option (428 passed, 1 failed); after the fix, the final full run passed. Slowest test was the OPD historical migration test (401.21s). |
| Insurance component tests | Passed in the current full frontend run; claims, pre-authorization and detail panels use canonical API response contracts rather than the former local payer-response simulator. |
| Pharmacy component tests | **3 passed**: live finalized prescription queue, FEFO dispense request with idempotency key and refreshed inventory issue history, and backend prerequisite errors surfaced without a false success state. The backend still owns quantity, stock, payer and billing-mapping validation. |
| `python manage.py check --database default` in existing API service | Passed: no issues. |
| `python manage.py makemigrations --check --dry-run` | Passed: no model migration drift. |
| Read-only isolated DB verification | Confirmed R-01 through R-16 role assignments; Director `last_login_at` and successful `auth.login` persisted; public website page and settings counts are both zero. |

The final backend run used the approved temporary test database, which was dropped after verification. Only `nextcare_dev` and the standard `postgres` database remain. No test ran destructively against the application `nextcare_dev` or the shared `D:\Nextcare` database.

## Not executed / not claimed

- The complete TC-001–TC-040 scenario set was not executed end to end in browser. See the TC traceability matrix below for backend regression references, the one clinical/governance constraint and items that remain unverified.
- Remaining live cross-dashboard persistence beyond the Reception registration/appointment → Doctor read-after-refresh workflow. Other module write lifecycles and handoffs are unverified.
- Cross-department ICU observation-to-nursing persistence in a real browser/database workflow.
- External payer, scheme, OTP, email or production-provider flows.
- Complete 44-module functional integration or release readiness.

## Source SRS traceability (TC-001–TC-040)

The scenario names below are from the hospital requirements document. “Backend coverage” means the named domain tests ran as part of the isolated **429/429** regression; it does not mean the exact TC was executed through the browser. The full 40-scenario end-to-end sequence and role-switched browser read-after-write remain unverified.

| TC | Scenario | Evidence / status |
|---|---|---|
| TC-001 | Register patient without mobile/email and issue unique UHID | Live cross-department test registered a synthetic patient without phone/email and confirmed the API returned a UHID; backend coverage: `patients/tests.py::test_registration_optional_phone_email_and_cr02_separation`. Unique-UHID behavior is covered by backend regression. |
| TC-002 | Search existing patient | Patient read/search endpoints and permission tests are in the regression; exact search scenario not browser-run |
| TC-003 | Detect possible duplicate patient | Backend coverage: `patients/tests.py::test_guardian_explicit_creation_defaults_and_advisory_duplicates` |
| TC-004 | Appointment availability and booking | Live browser flow selected an available API slot, booked it, then read the patient-linked appointment as the assigned doctor after reload; backend coverage: `appointments/tests.py::test_doctor_list_schedule_validation_and_availability`. |
| TC-005 | Queue token issuance | OPD queue token/check-in API tests are in the regression; exact receptionist UI scenario not browser-run |
| TC-006 | Record OPD clinical notes | Backend coverage: `opd/tests.py::test_b4_cd02_canonical_start_complete_sync_and_int02_service_variants` |
| TC-007 | Send prescription to pharmacy | Backend coverage: prescription/pharmacy queue integration tests; role-switched browser handoff not run |
| TC-008 | Lab order becomes available | Backend coverage: `laboratory/test_laboratory.py::test_order_creation_is_idempotent_and_rejects_payload_reuse` |
| TC-009 | Prevent release without required approvals | Backend coverage: `laboratory/test_laboratory.py::test_full_result_verification_approval_and_release_workflow` and technician-denial test |
| TC-010 | Admit patient and assign bed | Backend coverage: `ipd/tests.py::test_opd_recommendation_to_admission_bed_enforcement_and_rbac` |
| TC-011 | Prevent concurrent double bed allocation | Backend coverage: `beds/tests.py::test_concurrent_bed_allocation_prevents_double_allocation` |
| TC-012 | Transfer bed and preserve history/state | Backend coverage: `beds/tests.py::test_atomic_transfer_cross_bed_and_unclean_target_rejected` |
| TC-013 | Record nursing observations | Backend coverage: `nursing/tests.py::test_nursing_draft_vitals_nulls_validation_completion_immutability_and_handoff` |
| TC-014 | Block expired medication dispense | Backend pharmacy FEFO/expiry guards covered by the 429-test regression; exact TC browser path not run |
| TC-015 | Dispense available batch and deduct stock | Backend coverage: `prescriptions/test_pharmacy_queue.py::test_pharmacy_partial_dispense_emits_persisted_tariff_backed_billing_event_once` |
| TC-016 | Reject over-stock dispense | Backend pharmacy quantity/stock safeguards covered by the regression; browser workflow not run |
| TC-017 | Consolidate invoice accurately | Backend coverage: `billing/test_a2_invoice_lifecycle.py::test_invoice_aggregates_patient_encounter_and_admission_charges` |
| TC-018 | Partial payment leaves correct balance | Backend coverage: `payments/tests.py` partial collection lifecycle assertions |
| TC-019 | Prevent duplicate payment | Backend coverage: payment idempotency/reconciliation tests |
| TC-020 | Approve refund and audit it | Backend coverage: `payments/test_a4_refunds.py::test_ref_t01_to_t05_t07_t08_t12_to_t16_t18_to_t24_refund_lifecycle_and_reconciliation` |
| TC-021 | Block unauthorized discount / require approval | Discount validation exists; exact role-specific approval acceptance was not mapped or browser-run — **not verified** |
| TC-022 | Link insurance claim to patient and invoice | Backend coverage: `insurance/tests.py::test_ins_claim_lifecycle_documents_copay_settlement_reconciliation_and_receivables` |
| TC-023 | Post balanced journal | Backend coverage: `finance/tests.py::test_journal_posting_balances_audits_and_preserves_posted_entry` |
| TC-024 | Receive PO into inventory | Backend coverage: `procurement/tests.py::test_receipt_requires_approved_po_and_enforces_quantity_without_stock_posting` and inventory posting tests |
| TC-025 | Calculate payroll | Backend coverage: `payroll/tests.py::test_prl_end_to_end_calculation_maker_checker_payment_and_pdf` |
| TC-026 | Deny restricted patient record | Backend coverage: IAM patient isolation and MRD scoped access tests |
| TC-027 | Deny cross-patient portal access | Backend coverage: `patients/test_portal.py::test_patient_portal_identity_isolation_release_gates_and_pdfs` |
| TC-028 | Preserve finalized clinical amendment history | Backend coverage: `medical_records/tests.py::test_mrd_requests_consent_release_export_pdf_amendments_and_retention` |
| TC-029 | Restore backup | **Not executed**: user explicitly prohibits backups and restore operations in this task; SYS history remains read-only |
| TC-030 | Discharge patient | Backend coverage: `ipd/tests.py::test_authorized_discharge_pdf_emr_bridge_and_bed_cleaning_cycle` |
| TC-031 | Require bed cleaning after discharge | Backend coverage: IPD discharge and BED release/cleaning lifecycle tests |
| TC-032 | Reconcile management report totals | Backend coverage: `reporting/tests.py::test_rpt_source_reconciliation_ist_filters_and_clinical_modules` and role-scoped report tests; Management root API rendering tested separately |
| TC-033 | Register unidentified emergency patient | Backend coverage: `emergency/tests.py::test_er_temp_identity_billing_exception_stat_orders_and_reconciliation_merge` |
| TC-034 | Reconcile downtime records | Backend coverage: `rural_healthcare/tests.py::test_rur_downtime_batch_reconciliation_conflict_and_resolution` |
| TC-035 | Print prescription / invoice | Backend PDF authorization and stored-value tests passed; linked browser printing not run |
| TC-036 | Audit permission changes and enforce them | Backend coverage: IAM role/grant lifecycle, revocation and authorization tests |
| TC-037 | Assisted rural registration without smart/email dependency | Backend coverage: `rural_healthcare/tests.py::test_rur_assisted_registration_shared_family_phone_bilingual_and_pdf` |
| TC-038 | Reject unauthorized upload file types | Backend coverage: `medical_records/tests.py::test_mrd_document_classification_and_documentfile_security_fail_closed` |
| TC-039 | Guard finalized invoice cancellation | Backend coverage: `billing/test_a2_invoice_lifecycle.py::test_invoice_cancellation_lifecycle_charge_release_and_rejections` |
| TC-040 | Deny unauthorized API access | Backend coverage: IAM unauthenticated, wrong-workspace, revoked-grant and permission-denial tests |

Rows marked “Backend coverage” cite tests included in the previously passed isolated 429-test regression; they do not claim that the exact TC flow ran in a browser. TC-021 is explicitly not verified and TC-029 was prohibited. Live browser connectivity was established through a temporary host loopback bridge to a separate API process inside the existing integration container. Django reported `test_nextcare_dev` as both configured and connected database. The standard API service remained configured for `nextcare_dev`; no browser traffic was directed to it. Live cross-dashboard persistence is verified for one Reception patient-registration and appointment-booking path visible to Doctor after login and refresh; other operational handoffs remain unverified. The temporary bridge and API process were stopped and the authorized temporary database was dropped after acceptance.
