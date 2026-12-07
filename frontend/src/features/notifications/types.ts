export type NotificationPriority = "normal" | "high" | "urgent";

export interface NotificationItem {
  id: string;
  event_type: string;
  event_key: string;
  module_code: string;
  resource_type: string;
  resource_id: string | null;
  workspace_slug: string;
  department_id: string | null;
  title: string;
  message: string;
  priority: NotificationPriority;
  action_path: string;
  deep_link_allowed: boolean;
  correlation_id: string | null;
  created_at: string;
  read_at: string | null;
  is_read: boolean;
}

export interface NotificationUnreadCountData {
  unread_count: number;
  workspace_slug: string;
}

export interface NotificationMarkAllReadData {
  updated_count: number;
  unread_count: number;
  read_at: string;
  workspace_slug: string;
}
