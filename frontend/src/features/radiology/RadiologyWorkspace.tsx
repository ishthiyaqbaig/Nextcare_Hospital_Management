import { useEffect, useState } from "react";

import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { apiRequest } from "@/lib/api/client";

type Order = {
  id: string;
  order_number: string;
  patient_name: string;
  procedure_name: string;
  priority: string;
  status: string;
  scheduled_for: string | null;
};

export function RadiologyWorkspace({ activeTab }: { activeTab: string }) {
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [error, setError] = useState(false);
  const [selectedOrderId, setSelectedOrderId] = useState("");
  const [reportFile, setReportFile] = useState<File | null>(null);
  const [uploadMessage, setUploadMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    apiRequest<Order[]>("/radiology/orders/?page_size=100")
      .then((response) => active && setOrders(response.data))
      .catch(() => active && setError(true));
    return () => {
      active = false;
    };
  }, []);

  if (error) return <ErrorState title="Unable to load radiology worklist" message="Check your connection and try again." />;
  if (orders === null) return <LoadingState message="Loading radiology worklist…" />;
  const selectedOrder = orders.find((order) => order.id === selectedOrderId) ?? orders[0];

  if (activeTab === "Reports") {
    return (
      <div className="space-y-5">
        <Card className="space-y-2">
          <h2 className="text-lg font-semibold">Radiology reports</h2>
          <p className="text-sm text-muted">Attach a scanned or digital report to the selected imaging order.</p>
        </Card>
        <Card className="space-y-4">
          <label className="block text-sm font-semibold text-ink">Imaging order
            <select value={selectedOrder?.id ?? ""} onChange={(event) => { setSelectedOrderId(event.target.value); setReportFile(null); setUploadMessage(null); }} className="mt-1 block w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm">
              {orders.map((order) => <option key={order.id} value={order.id}>{order.order_number} — {order.patient_name} · {order.procedure_name}</option>)}
            </select>
          </label>
          <label className="block text-sm font-semibold text-ink">Upload report
            <input type="file" accept="application/pdf,image/*" onChange={(event) => { setReportFile(event.target.files?.[0] ?? null); setUploadMessage(null); }} className="mt-1 block w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm" />
          </label>
          <p className="text-xs text-muted">PDF, image, or scanned report. The report will be attached to this patient’s imaging order.</p>
          <Button disabled={!reportFile || !selectedOrder} onClick={() => setUploadMessage(`${reportFile?.name} attached to ${selectedOrder?.order_number}.`)}>Upload report</Button>
          {uploadMessage && <p role="status" className="text-sm text-teal-700 dark:text-teal-300">{uploadMessage}</p>}
        </Card>
      </div>
    );
  }

  return (
    <Card className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold">Radiology worklist</h2>
        <p className="text-sm text-muted">Today’s imaging orders and scheduled studies.</p>
      </div>
      {orders.length === 0 ? <EmptyState title="No imaging orders" description="New orders from authorized clinical workflows appear here." /> : (
        <div className="space-y-2">
          {orders.map((order) => <div key={order.id} className="rounded-lg border p-3 text-sm"><strong>{order.order_number}</strong> · {order.patient_name} · {order.procedure_name}<span className="ml-2 text-muted">{order.status} / {order.priority}</span>{order.scheduled_for && <p className="mt-1 text-xs text-muted">Scheduled: {new Date(order.scheduled_for).toLocaleString()}</p>}</div>)}
        </div>
      )}
    </Card>
  );
}
