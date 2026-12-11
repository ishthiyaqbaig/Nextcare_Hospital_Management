import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from "react";

import { DataTable } from "@/components/shared/DataTable";
import { LoadingState } from "@/components/shared/StateViews";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

import {
  createInventoryItem,
  createInventoryStore,
  listInventoryItems,
  listInventoryStores,
  listStockBatches,
  setInventoryItemActive,
  setInventoryStoreActive,
  type InventoryItem,
  type InventoryStore,
  type StockBatch,
} from "./api";

type InventoryTab = "Overview" | "Stores" | "Items" | "Batches";

function messageFor(error: unknown): string {
  return error instanceof Error ? error.message : "The inventory request could not be completed.";
}

function LoadError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div role="alert" className="rounded-xl border border-danger/30 bg-danger/5 p-4 text-sm text-danger">
      <p>{message}</p>
      <Button className="mt-3" variant="secondary" onClick={onRetry}>Retry</Button>
    </div>
  );
}

export function InventoryWorkspace({ activeTab }: { activeTab: string }) {
  const tab = (activeTab as InventoryTab) || "Overview";
  const [stores, setStores] = useState<InventoryStore[]>([]);
  const [items, setItems] = useState<InventoryItem[]>([]);
  const [batches, setBatches] = useState<StockBatch[]>([]);
  const [counts, setCounts] = useState({ stores: 0, items: 0, batches: 0 });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [storeCode, setStoreCode] = useState("");
  const [storeName, setStoreName] = useState("");
  const [storeLocation, setStoreLocation] = useState("");
  const [storeType, setStoreType] = useState<InventoryStore["store_type"]>("general");
  const [itemCode, setItemCode] = useState("");
  const [itemName, setItemName] = useState("");
  const [itemCategory, setItemCategory] = useState("");
  const [unitOfMeasure, setUnitOfMeasure] = useState("");
  const [reorderLevel, setReorderLevel] = useState("");
  const [batchTracked, setBatchTracked] = useState(false);
  const [expiryTracked, setExpiryTracked] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      if (tab === "Stores") {
        const result = await listInventoryStores();
        setStores(result.items);
        setCounts((current) => ({ ...current, stores: result.count }));
      } else if (tab === "Items") {
        const result = await listInventoryItems();
        setItems(result.items);
        setCounts((current) => ({ ...current, items: result.count }));
      } else if (tab === "Batches") {
        const result = await listStockBatches();
        setBatches(result.items);
        setCounts((current) => ({ ...current, batches: result.count }));
      } else if (tab === "Overview") {
        const [storeResult, itemResult, batchResult] = await Promise.all([
          listInventoryStores(), listInventoryItems(), listStockBatches(),
        ]);
        setCounts({
          stores: storeResult.count,
          items: itemResult.count,
          batches: batchResult.count,
        });
      }
    } catch (err) {
      setError(messageFor(err));
    } finally {
      setLoading(false);
    }
  }, [tab]);

  useEffect(() => { void load(); }, [load]);

  const submitStore = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    try {
      await createInventoryStore({
        store_code: storeCode,
        name: storeName,
        location_description: storeLocation,
        store_type: storeType,
      });
      setStoreCode(""); setStoreName(""); setStoreLocation("");
      setNotice("Store created.");
      await load();
    } catch (err) { setError(messageFor(err)); }
  };

  const submitItem = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    try {
      await createInventoryItem({
        item_code: itemCode,
        item_name: itemName,
        category: itemCategory,
        unit_of_measure: unitOfMeasure,
        reorder_level: reorderLevel,
        is_batch_tracked: batchTracked,
        is_expiry_tracked: expiryTracked,
      });
      setItemCode(""); setItemName(""); setItemCategory("");
      setUnitOfMeasure(""); setReorderLevel("");
      setBatchTracked(false); setExpiryTracked(false);
      setNotice("Item created.");
      await load();
    } catch (err) { setError(messageFor(err)); }
  };

  const toggleStore = async (row: InventoryStore) => {
    setError(null);
    try {
      await setInventoryStoreActive(row.id, !row.is_active);
      setNotice(`Store ${row.is_active ? "deactivated" : "activated"}.`);
      await load();
    } catch (err) { setError(messageFor(err)); }
  };

  const toggleItem = async (row: InventoryItem) => {
    setError(null);
    try {
      await setInventoryItemActive(row.id, !row.is_active);
      setNotice(`Item ${row.is_active ? "deactivated" : "activated"}.`);
      await load();
    } catch (err) { setError(messageFor(err)); }
  };

  const shell = (content: ReactNode) => (
    <div className="space-y-4">
      {notice && <p role="status" className="text-sm text-success">{notice}</p>}
      {error && <LoadError message={error} onRetry={() => void load()} />}
      {loading ? <LoadingState message="Fetching authorized inventory data." /> : content}
    </div>
  );

  if (tab === "Overview") {
    return shell(
      <div className="grid gap-4 md:grid-cols-3">
        {(["stores", "items", "batches"] as const).map((name) => (
          <Card key={name} className="space-y-2">
            <p className="text-xs uppercase tracking-wide text-muted">{name}</p>
            <p className="text-2xl font-semibold text-ink">{counts[name]}</p>
            <p className="text-sm text-muted">Registered {name} records</p>
          </Card>
        ))}
      </div>,
    );
  }

  if (tab === "Stores") {
    return shell(
      <div className="space-y-4">
        <Card>
          <form className="grid gap-3 md:grid-cols-2" onSubmit={(event) => void submitStore(event)}>
            <label className="text-sm">Store code<input required maxLength={30} value={storeCode} onChange={(e) => setStoreCode(e.target.value)} className="mt-1 w-full rounded-md border border-line bg-surface p-2" /></label>
            <label className="text-sm">Name<input required maxLength={120} value={storeName} onChange={(e) => setStoreName(e.target.value)} className="mt-1 w-full rounded-md border border-line bg-surface p-2" /></label>
            <label className="text-sm">Location description<input maxLength={200} value={storeLocation} onChange={(e) => setStoreLocation(e.target.value)} className="mt-1 w-full rounded-md border border-line bg-surface p-2" /></label>
            <label className="text-sm">Store type<select value={storeType} onChange={(e) => setStoreType(e.target.value as InventoryStore["store_type"])} className="mt-1 w-full rounded-md border border-line bg-surface p-2"><option value="general">General</option><option value="pharmacy">Pharmacy</option><option value="central">Central</option><option value="department">Department</option></select></label>
            <div className="md:col-span-2"><Button type="submit">Create store</Button></div>
          </form>
        </Card>
        <DataTable columns={[
          { key: "store_code", header: "Code", render: (row) => row.store_code },
          { key: "name", header: "Name", render: (row) => row.name },
          { key: "type", header: "Type", render: (row) => row.store_type },
          { key: "location", header: "Location", render: (row) => row.location_description || "—" },
          { key: "active", header: "Status", render: (row) => row.is_active ? "Active" : "Inactive" },
          { key: "action", header: "Action", render: (row) => <Button variant="secondary" onClick={() => void toggleStore(row)}>{row.is_active ? "Deactivate" : "Activate"}</Button> },
        ]} rows={stores} rowKey={(row) => row.id} />
      </div>,
    );
  }

  if (tab === "Items") {
    return shell(
      <div className="space-y-4">
        <Card>
          <form className="grid gap-3 md:grid-cols-2" onSubmit={(event) => void submitItem(event)}>
            <label className="text-sm">Item code<input required maxLength={60} value={itemCode} onChange={(e) => setItemCode(e.target.value)} className="mt-1 w-full rounded-md border border-line bg-surface p-2" /></label>
            <label className="text-sm">Item name<input required maxLength={180} value={itemName} onChange={(e) => setItemName(e.target.value)} className="mt-1 w-full rounded-md border border-line bg-surface p-2" /></label>
            <label className="text-sm">Category<input required maxLength={60} value={itemCategory} onChange={(e) => setItemCategory(e.target.value)} className="mt-1 w-full rounded-md border border-line bg-surface p-2" /></label>
            <label className="text-sm">Unit of measure<input required maxLength={30} value={unitOfMeasure} onChange={(e) => setUnitOfMeasure(e.target.value)} className="mt-1 w-full rounded-md border border-line bg-surface p-2" /></label>
            <label className="text-sm">Reorder level<input required type="number" min="0" step="0.001" value={reorderLevel} onChange={(e) => setReorderLevel(e.target.value)} className="mt-1 w-full rounded-md border border-line bg-surface p-2" /></label>
            <div className="flex flex-wrap items-center gap-4 text-sm">
              <label className="flex items-center gap-2"><input type="checkbox" checked={batchTracked} onChange={(e) => setBatchTracked(e.target.checked)} />Batch tracked</label>
              <label className="flex items-center gap-2"><input type="checkbox" checked={expiryTracked} onChange={(e) => setExpiryTracked(e.target.checked)} />Expiry tracked</label>
            </div>
            <div className="md:col-span-2"><Button type="submit">Create item</Button></div>
          </form>
        </Card>
        <DataTable columns={[
          { key: "item_code", header: "Code", render: (row) => row.item_code },
          { key: "item_name", header: "Name", render: (row) => row.item_name },
          { key: "category", header: "Category", render: (row) => row.category },
          { key: "uom", header: "Unit", render: (row) => row.unit_of_measure },
          { key: "reorder", header: "Reorder level", render: (row) => row.reorder_level },
          { key: "tracking", header: "Tracking", render: (row) => [row.is_batch_tracked && "Batch", row.is_expiry_tracked && "Expiry"].filter(Boolean).join(" · ") || "Standard" },
          { key: "status", header: "Status", render: (row) => row.is_active ? "Active" : "Inactive" },
          { key: "action", header: "Action", render: (row) => <Button variant="secondary" onClick={() => void toggleItem(row)}>{row.is_active ? "Deactivate" : "Activate"}</Button> },
        ]} rows={items} rowKey={(row) => row.id} />
      </div>,
    );
  }

  return shell(
    <Card>
      <h2 className="text-base font-semibold text-ink">Stock batches</h2>
      <p className="mt-1 text-sm text-muted">Batch quantities and status are read from recorded stock batches. Receipts, adjustments, and stock movement are outside this implementation slice.</p>
      <div className="mt-4">
        <DataTable columns={[
          { key: "item", header: "Item", render: (row) => `${row.item_code} · ${row.item_name}` },
          { key: "store", header: "Store", render: (row) => `${row.store_code} · ${row.store_name}` },
          { key: "batch", header: "Batch", render: (row) => row.batch_number || "—" },
          { key: "expiry", header: "Expiry", render: (row) => row.expiry_date || "—" },
          { key: "quantity", header: "Quantity on hand", render: (row) => row.quantity_on_hand },
          { key: "status", header: "Status", render: (row) => row.status },
        ]} rows={batches} rowKey={(row) => row.id} />
      </div>
    </Card>,
  );
}
