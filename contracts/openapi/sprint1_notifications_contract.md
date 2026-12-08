# Sprint 1 Shared Persistent Notifications & PDF Helper Contract (V3)

> **Owners:** Developer A (Backend + Shared Helpers) → Developer B (Shared V4 Frontend Notification Bell & Clinical Modules)  
> **Scope Authority:** [sprint1_notifications_contract.md](sprint1_notifications_contract.md) (Shared Persistent Notifications & PDF Helpers, canonical Sprint 1 baseline), [realtime.envelope.v1.schema.json](../events/realtime.envelope.v1.schema.json)

## 1. REST Endpoints (`/api/v1/notifications/`)

All routes require an active authenticated session cookie (`nextcare_sessionid`) bound to a valid, non-revoked `UserSession` and active `WorkspaceGrant` (`check_portal_permission`). `POST` actions enforce CSRF (`X-CSRFToken`). Accessing another user's or out-of-scope notification returns `404`; inactive/revoked grants return `403`; unauthenticated requests return `401`.

1. **`GET /api/v1/notifications/`**
   - Query params (all optional):
     - `unread_only`: `"true"` | `"false"`
     - `event_type`: one approved event code (see §2)
     - `priority`: `"normal"` | `"high"` | `"urgent"`
     - `page`, `page_size` (standard `NextCarePageNumberPagination`, default `20`, max `100`)
   - Response (`200 OK`, standard `{data, meta, links}` envelope):
     - `data`: array of `Notification` items ordered newest-first (`-created_at, -id`):
       ```json
       {
         "id": "uuid",
         "event_type": "bil.invoice_finalized",
         "event_key": "bil-inv-final-...",
         "module_code": "FR-BIL",
         "resource_type": "invoice",
         "resource_id": "uuid|null",
         "workspace_slug": "billing",
         "department_id": "uuid|null",
         "title": "Invoice INV-2026-001003 finalized",
         "message": "Finalized invoice is ready for collection and PDF download.",
         "priority": "normal",
         "action_path": "/portal/billing",
         "deep_link_allowed": true,
         "correlation_id": "uuid|null",
         "created_at": "ISO-8601 timestamp",
         "read_at": "ISO-8601 timestamp | null",
         "is_read": false
       }
       ```
     - **`deep_link_allowed`:** Server-rechecked boolean indicating whether the authenticated user currently holds an active grant for `action_path`'s target portal and required department scope. Developer B's shared bell should disable/hide direct workspace jump links when `deep_link_allowed === false` (or handle client-side route recheck cleanly).

2. **`GET /api/v1/notifications/unread-count/`**
   - Response (`200 OK`):
     ```json
     {
       "data": {
         "unread_count": 3,
         "workspace_slug": "billing"
       },
       "meta": { "request_id": "...", "timestamp": "...", "pagination": null },
       "links": null
     }
     ```

3. **`POST /api/v1/notifications/{notification_id}/read/`**
   - Body: empty (`request=None`); requires CSRF header `X-CSRFToken`.
   - Semantics: Idempotent first-write-wins (`read_at` is set once and preserved on repeat POSTs; writes immutable `AuditEvent` `notification.read` on first read). Returns `200 OK` with updated `Notification` object, or `404` if missing / outside user, workspace, or department scope.

4. **`POST /api/v1/notifications/read-all/`**
   - Body (optional): `{}` or `{"event_type": "<approved_event_type>"}`; requires CSRF header `X-CSRFToken`.
   - Response (`200 OK`):
     ```json
     {
       "data": {
         "updated_count": 3,
         "unread_count": 0,
         "read_at": "ISO-8601 timestamp",
         "workspace_slug": "billing"
       }
     }
     ```

## 2. Approved Notification `event_type` Catalogue (`APPROVED_NOTIFICATION_EVENT_TYPES`)

- `adm.master_changed`, `iam.grant_changed`, `sys.processing_failure`
- `pat.registered`, `apt.confirmed`, `apt.cancelled`, `que.checked_in`, `que.called`
- `nur.completed`, `opd.completed`, `emr.allergy_changed`, `rx.finalized`
- `bil.charge_ready`, `bil.invoice_finalized`, `bil.charge_reconciliation_required`
- `pay.payment_recorded`, `pay.refund_requested`, `pay.refund_approved`, `pay.refund_rejected`, `pay.refund_completed`
- `lab.order_created`, `lab.report_released`, `lab.result_critical`

## 3. WebSocket Realtime Invalidation (`realtime.envelope.v1`)

- Active connections on `/ws/v1/workspace/<workspace_slug>/` (`WorkspaceNotificationConsumer`) automatically join server-verified user groups (`user_{user_id}` and `user_{user_id}_ws_{workspace_slug}`).
- When a durable notification commits, `transaction.on_commit` emits a zero-PHI invalidation envelope matching `contracts/events/realtime.envelope.v1.schema.json`:
  - `event_type`: `"notification.created"`
  - `resource_type`: `"notification"`
  - `resource_id`: `<notification.id>`
  - `status`: `"unread"` | `"read"`
  - `department_id`: `<uuid|null>`
- **No `title`, `message`, patient identity, or clinical values ever travel over WebSocket.** On receiving `notification.created` (or on socket reconnect), the V4 frontend bell refreshes `GET /api/v1/notifications/unread-count/` and (when opened) `GET /api/v1/notifications/`. WS failures never roll back or block committed REST/Celery operations.

## 4. Backend Service Helper Signatures (For A & B Modules)

Implemented in `backend/apps/notifications/services.py`:
- `resolve_scoped_recipients(*, workspace_slug, department_id=None, role_codes=None, required_permission=None, exclude_user_ids=None) -> list[User]`
- `create_notifications_for_users(*, recipient_users, event_type, event_key, title, message, resource_type, resource_id=None, module_code="", workspace_slug="", department_id=None, priority="normal", action_path="", correlation_id=None, created_by=None) -> list[Notification]`
- `notify_scoped_recipients(...)` / `try_notify_scoped_recipients(...)`: server-side recipient resolution + idempotent `(recipient_user, event_key)` persistence + post-commit zero-PHI WS invalidation.
- Shared ReportLab PDF helper signatures (`backend/apps/common/pdf.py`):
  - `build_hospital_pdf_document(*, hospital_name, hospital_lines, document_title, document_number, metadata_rows, table_headers, table_rows, col_widths_mm, summary_rows, notes=None, watermark_text=None) -> bytes`
  - `PdfBinaryRenderer`, `format_ist_datetime(dt) -> str`
