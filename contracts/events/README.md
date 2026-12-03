# Event & WebSocket Contracts (`contracts/events/`)

Defines cross-domain outbox event schemas and `/ws/v1/` real-time invalidation envelopes per `01_architecture_and_db.md` §4.2–4.4 and `02_api_and_socket_specs.md` §42.

- `billing.charge_requested.v1.schema.json` — Clinical/Pharmacy → Billing charge posting contract.
- `realtime.envelope.v1.schema.json` — Privacy-safe WebSocket notification envelope (REST remains authoritative; no PHI on public queue displays).
