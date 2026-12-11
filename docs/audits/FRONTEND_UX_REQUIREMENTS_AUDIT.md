# Frontend UX requirements audit

This audit compares the consolidated frontend UX requirements supplied on 11 December 2026 with the current repository. It distinguishes working implementations from route-level previews so that a visible screen is not mistaken for a delivered workflow.

## Implemented

- Public website and authenticated application are separated, with a single entry at `/gateway` and role/workspace routing after sign-in.
- Authentication uses a server-backed session; workspace grants are loaded from the API. The application shell filters accessible workspaces and rejects an unauthorised workspace route.
- The public landing page has the required hospital-first header, service discovery, patient portal entry, connected NextCare system view, responsive layouts and no patient-journey visualization.
- The public NextCare system now represents all nine required functional categories as one selectable connected ecosystem.
- Permission-aware, multi-workspace staff navigation and shared patient workspace entry points are present. Backend endpoints consistently use permission classes for the implemented workflows.
- Patient registration (including duplicate checks), patient portal, appointment creation/approval/rejection/rescheduling/cancellation, queue check-in, clinical, laboratory, radiology, pharmacy, billing, finance, HR, assets and facilities workflows have code and automated coverage in the repository.
- Appointment transitions and sensitive clinical/operational actions have audit and permission checks in the implemented backend modules.

## Not yet implemented or incomplete

- The unified login is still a workspace-selection gateway followed by a workspace-specific credential form. It does not yet provide the required single credential form that routes patients and staff automatically.
- Password reset by email link or mobile OTP is absent. Privileged-account MFA is modelled but not implemented as an enrollment and verification flow.
- Public patient self-registration and identity-verification/review flow are absent; only authorised staff registration is implemented.
- The public contact section does not yet have verified phone, emergency number, email, hours, directions or an enquiry submission flow. These must be configured with hospital-approved data and a receiving endpoint before launch.
- Public health packages, announcements, FAQs, privacy policy, terms of use and authorised website-content management are not implemented as complete public workflows.
- Several roles/modules have an application shell but display a deliberate `Preview only (P2)` placeholder, notably unimplemented workspace tabs. They are not complete role dashboards.
- Detailed role dashboard KPI/widget layouts, complete module/submodule/feature permission matrix, every report screen/export, and all forty-four module layouts remain incomplete or await the configured hospital policy described in the requirements.
- Exact appointment alternative-suggestion expiry and cancellation policy values remain configuration decisions, as the requirements document states.

## Verification basis

The assessment is based on the live React route tree, `WorkspaceView` preview states, IAM and appointment APIs, and the frontend/backend test suites. It does not treat UI-only visibility as authorization; server-side permission enforcement is required and is present for the implemented APIs.
