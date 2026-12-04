# Event & WebSocket Contracts (`contracts/events/`)

Defines cross-domain outbox event schemas, cross-module integration rules between Developer A (ERP/Shared) and Developer B (Clinical HMS), and `/ws/v1/` real-time invalidation envelopes per `01_architecture_and_db.md` §4.2–4.4 and `02_api_and_socket_specs.md` §29.

- [integration_register.md](integration_register.md) — **Canonical Cross-Module Integration Register (`INT-01`–`INT-15`)**: Producer/consumer ownership, payload versions, validation, scope, transaction boundaries, idempotency, retries, and acceptance evidence.
- `billing.charge_requested.v1.schema.json` — Clinical/Diagnostic/Pharmacy (`B`) & Support (`A`) → Billing (`A`) charge posting contract.
- `realtime.envelope.v1.schema.json` — Privacy-safe WebSocket notification envelope (REST remains authoritative; zero PHI on public queue displays).
