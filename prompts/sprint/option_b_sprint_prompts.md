# Option B Phase Execution Prompts (Phases 0–9)

> **Master Plan:** [option_b_master_implementation_plan.md](option_b_master_implementation_plan.md) | **Phase 1 Detailed Prompts:** [sprint1_member_a_prompt.md](sprint1_member_a_prompt.md) & [sprint1_member_b_prompt.md](sprint1_member_b_prompt.md)<br>
> **Dec 7–8 Demo Target:** [accelerated_dec7_sprint_plan.md](accelerated_dec7_sprint_plan.md) | **Cross-Module Contracts:** [integration_register.md](../../contracts/events/integration_register.md)

Use the template below at the start of every Option B phase under **Domain-Based Full-Stack Development with Contract-First Parallel Implementation (`Task 03E-R`)**: Developer A (`@ishthiyaqbaig`) owns the 22 ERP & Shared Backend modules full-stack (+ `config/`, `iam`, `integration`, migrations review); Developer B (`@Abhiramtshetty`) owns the 22 Clinical HMS modules full-stack (+ shared V4 React shell, components, API/WS client). Feature checkpoints merge via ancestry-preserving PRs (`--no-ff`) into `integration/sprint-NN`. Every phase satisfies the 19-step checkpoint protocol & 14-stage [sprint_audit_protocol.md](../../docs/runbooks/sprint_audit_protocol.md) plus independent Session C verification ([post_merge_sprint_audit.md](../shared/post_merge_sprint_audit.md)) — never pre-create empty future audit reports.

---

## Standard Phase / Checkpoint Execution Template (Developer A + Developer B)

```text
Implement Option B Phase [N] / Checkpoint [P<N>-CP<XX>] ([MODULE IDS]) under Domain-Based Full-Stack rules (Task 03E-R).
1. Read AGENTS.md, MEMBER_A.md / MEMBER_B.md, docs/specifications/01–07, docs/requirements/traceability_matrix.md, contracts/openapi/api_coverage_matrix.md, contracts/events/integration_register.md, prompts/shared/contract_handoff.md, and docs/runbooks/sprint_audit_protocol.md.
2. Complete all 18 Contract-First pre-checkpoint definitions (requirements, V4 pages, REST/outbox schemas, scopes, DB constraints, events, fixtures) with joint A+B approval BEFORE coding.
3. Implement full-stack vertical slices within your owned domain on feat/<a|b>-<module> (Django models/migrations/services/APIs/tests + V4 React screens/Vitest consuming shared B UI components and shared A IAM/audit/outbox contracts). Submit Django migrations for Developer A review and shared UI updates for Developer B review.
4. Merge checkpoint PRs via --no-ff into integration/sprint-[NN], verify live API + PostgreSQL persistence + browser UI with zero unauthorized cross-domain writes, and resolve defects before next checkpoint.
5. After final checkpoint, run Session C audit (prompts/shared/post_merge_sprint_audit.md) in isolated D:\Nextcare-integration; resolve all Critical/High defects before owner acceptance and final PR to main.
```

---

## Phase-by-Phase Scope, Parallel Allocation, Contracts & Gates (Phases 0–9)

| Phase | Developer A Full-Stack Modules | Developer B Full-Stack Modules | Key Cross-Module Contracts | Required Tests & Acceptance Evidence | Exclusions / Deferred |
|---|---|---|---|---|---|
| **0** | `FR-ADM`, `FR-IAM`, `FR-SYS` (foundation) | V4 Shell, Shared UI Kit, API/WS Client, Dev B Full-Stack Setup | `INT-13` (IAM/ADM/Audit/Outbox baseline) | Lockout, CSRF, portal split, nullable-dept scope, negative auth, `AuditEvent` immutability (`TC-036`, `TC-040`) | MFA & Break-Glass runtime activation deferred to Phase 7/9 |
| **1** | `FR-BIL` (28 foundation + `INT-01`/`02` consumer) + migration/shared review | `FR-PAT`, `FR-APT`, `FR-QUE` (full-stack + Portals `2`, `3` UI) | [sprint1_reception_contracts.md](../../contracts/openapi/sprint1_reception_contracts.md), `INT-01` | `TC-001`..`TC-005`, `TC-040`; registration without phone/email; slot `409`; zero PHI public queue; billing charge intake smoke | OPD clinical notes, lab execution & payment settlement in Phase 2 |
| **2** | `FR-BIL` (full), `FR-PAY` (invoices, payments, refunds, counters, PDFs) | `FR-OPD`, `FR-EMR`, `FR-RX` (full-stack + Portal `3` Doctor UI) | `INT-02` (`OPD -> BIL`), early `INT-10` (`COM`) | `TC-006`, `TC-007`, `TC-017`..`TC-022`, `TC-035`, `TC-039`; immutable notes/invoices; `R-03` Rx signature lock | IPD/ER & Lab/Rad execution in Phases 3–4 |
| **3** | `FR-INV` (FEFO/stock core unlocked early), `FR-PRO` (Portal `18`) | `FR-LAB`, `FR-RAD` (Spec 07 Complete), `FR-PHM` (Portals `10`, `11`, `13`) | `INT-03` (`LAB`/`RAD -> BIL`), `INT-04` (`PHM -> INV + BIL`), `FR-SYS` `document_files` | `TC-008`, `TC-009`, `TC-014`..`TC-016`, `TC-038`, **`TC-RAD-001`..`010`**; quarantine/magic-byte check; expired batch blocked | Live DICOM/PACS (`Orthanc`) & thermal/barcode printers gated `[COND]` |
| **4** | `FR-INS`, `FR-GOV`, `FR-FIN` (COA, balanced GL) + `HSK`/`DIE`/`CSSD`/`AMB` contracts | `FR-ER` (zero pay gate), `FR-BED` (before `IPD`), `FR-IPD`, `FR-NUR` (Portals `4`, `5`, `6`) | `INT-05` (`IPD -> BIL/INS`), `INT-14` (`FIN`), `INT-06`–`09` contracts | `TC-010`..`TC-013`, `TC-023`, `TC-031`, `TC-033`; ER STAT zero advance payment; concurrent bed `409`; unbalanced GL `400` | Live TPA/PM-JAY gateways gated behind `[COND]` |
| **5** | `FR-HSK`, `FR-DIE`, `FR-CSSD` (Portal `19` Facilities cleaning/diet/sterile) | `FR-ICU`, `FR-OT`, `FR-MAT`, `FR-BBK` (Portals `7`, `8`, `9`, `12`) | `INT-06` (`BED <-> HSK`), `INT-07` (`NUR/EMR -> DIE`), `INT-08` (`OT <-> CSSD`) | `TC-024`, `TC-030`; uncleaned bed allocation `409`; failed CSSD cycle blocked; food allergy/NPO visible; blood compatibility gate | ICU monitor streaming adapters gated `[COND]` |
| **6** | `FR-HR`, `FR-ATT`, `FR-PRL` (+ `FR-FIN` payroll posting, Portal `17`) | `FR-RUR`, `FR-MRD` (Portals `2` rural outreach & `20` MRD) | `INT-13` (`HR -> IAM`), `INT-14` (`PRL -> FIN`), `INT-12` (`MRD` clearance) | `TC-025`, `TC-037`; HR privacy isolation; payroll lock; zero smartphone req for rural outreach; audited MRD export | Biometric attendance & legal retention `[POL]` |
| **7** | `FR-AST`, `FR-AMB`, `FR-MOR` (+ IAM MFA/Break-Glass) | `FR-POR` (released-only self portal), `FR-TEL`, `FR-WEB` (Portals `22`, `23`) | `INT-09` (`AMB -> ER/BIL`), `INT-12` (`IPD/MRD -> MOR`), `INT-15` | `TC-027`, **`TC-RAD-006`**; patient cross-access & unapproved report block; mortuary ID/MLC check; zero PHI on website | External SMS/WA, video SDK & online payment gateways `[COND]` |
| **8** | `FR-COM`, `FR-QLT`, `FR-RPT` (enterprise reporting consuming B metrics) + `FR-SYS` backup | Clinical completion, clinical KPI aggregates (`INT-11`), localization & UI polish | `INT-10` (`All -> COM`), `INT-11` (`Clinical -> RPT/QLT`) | `TC-032`; report 1:1 DB reconciliation; CAPA closure; zero sensitive narrative in external alerts | Official executive KPI formula sign-off `[POL]` |
| **9** | **Joint Full-System Verification, DR Drill, WCAG & UAT Gate:** Both devs + Session C verify full merged system in `D:\Nextcare-integration`, execute `TC-029` backup/restore drill, Playwright E2E, SQL/load tuning, WCAG 2.2 AA, and hospital §§68–70 / §63 UAT sign-off (`DEL-001..024`). | | All `INT-01`–`INT-15` end-to-end | `TC-001`..`TC-040` + `TC-RAD-001`..`010` full regression; zero Critical/High defects | Production launch blocked until hospital §§68–70 approval |
