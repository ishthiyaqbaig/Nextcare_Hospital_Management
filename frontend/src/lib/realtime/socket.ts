export interface RealtimeEnvelope {
  event_id?: string;
  event_type: string;
  schema_version: number;
  resource_type?: string;
  resource_id?: string;
  version?: number;
  occurred_at?: string;
  correlation_id?: string;
}

export function buildWebSocketUrl(path: string): string {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const base = import.meta.env.VITE_WS_URL || "/ws/v1";
  const normalized = path.startsWith("/") ? path : `/${path}`;
  return `${protocol}//${window.location.host}${base}${normalized}`;
}
