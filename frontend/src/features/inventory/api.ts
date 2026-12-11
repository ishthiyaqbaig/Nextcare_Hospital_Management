import { apiRequest } from "@/lib/api/client";

export interface InventoryStore {
  id: string;
  store_code: string;
  name: string;
  location_description: string | null;
  store_type: "pharmacy" | "general" | "central" | "department";
  is_active: boolean;
  created_at: string;
}

export interface InventoryItem {
  id: string;
  item_code: string;
  item_name: string;
  category: string;
  unit_of_measure: string;
  reorder_level: string;
  is_batch_tracked: boolean;
  is_expiry_tracked: boolean;
  is_active: boolean;
}

export interface StockBatch {
  id: string;
  inventory_item_id: string;
  item_code: string;
  item_name: string;
  store_id: string;
  store_code: string;
  store_name: string;
  batch_number: string | null;
  received_at: string;
  expiry_date: string | null;
  unit_cost: string;
  quantity_on_hand: string;
  status: "available" | "quarantined" | "expired" | "blocked";
}

interface ApiList<T> {
  data: T[];
  meta?: { pagination?: { count?: number } };
}

async function getList<T>(path: string): Promise<{ items: T[]; count: number }> {
  const result = await apiRequest<T[]>(path) as ApiList<T>;
  return {
    items: Array.isArray(result.data) ? result.data : [],
    count: result.meta?.pagination?.count ?? result.data?.length ?? 0,
  };
}

export const listInventoryStores = () => getList<InventoryStore>("/inventory/stores/?page_size=100");
export const listInventoryItems = () => getList<InventoryItem>("/inventory/items/?page_size=100");
export const listStockBatches = () => getList<StockBatch>("/inventory/batches/?page_size=100");

export async function createInventoryStore(payload: {
  store_code: string;
  name: string;
  location_description?: string;
  store_type: InventoryStore["store_type"];
}): Promise<InventoryStore> {
  const result = await apiRequest<InventoryStore>("/inventory/stores/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return result.data;
}

export async function setInventoryStoreActive(id: string, is_active: boolean): Promise<InventoryStore> {
  const result = await apiRequest<InventoryStore>(`/inventory/stores/${encodeURIComponent(id)}/`, {
    method: "PATCH",
    body: JSON.stringify({ is_active }),
  });
  return result.data;
}

export async function createInventoryItem(payload: {
  item_code: string;
  item_name: string;
  category: string;
  unit_of_measure: string;
  reorder_level: string;
  is_batch_tracked: boolean;
  is_expiry_tracked: boolean;
}): Promise<InventoryItem> {
  const result = await apiRequest<InventoryItem>("/inventory/items/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return result.data;
}

export async function setInventoryItemActive(id: string, is_active: boolean): Promise<InventoryItem> {
  const result = await apiRequest<InventoryItem>(`/inventory/items/${encodeURIComponent(id)}/`, {
    method: "PATCH",
    body: JSON.stringify({ is_active }),
  });
  return result.data;
}
