# Isolated demo workspace architecture

Mock workspaces do not emulate the network API. They use a typed local provider with curated synthetic seed rows, module-specific columns and workflow states, and explicit local create/advance actions. Storage keys are `nextcare.demo.module.{CODE}.{workspaceGrantId}.v1`, so data stays separate by module and workspace grant in the current browser origin. No data is shared with another module, backend, or browser.

The UI labels every mock as **DEMO WORKSPACE · SYNTHETIC DATA**, asks users not to enter patient or staff identifiers, and states that changes remain local. Live API failures never switch a screen into demo mode. The BED preview rejects duplicate bed identifiers. Preview transitions are illustrative and do not encode clinical or operational policy.

Demo storage is unencrypted browser local storage, untrusted, and visible to users of the same browser profile. Use synthetic data only. Clearing the corresponding `nextcare.demo.module.*` local-storage key clears that module preview. Do not use these previews for real care, audit, finance, staffing, or compliance records.
