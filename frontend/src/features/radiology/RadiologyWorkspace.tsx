import { useEffect, useState } from "react";

import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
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
  if (activeTab !== "Overview" && activeTab !== "Orders" && activeTab !== "Schedule") {
    return <EmptyState title="Reports" description="Reports are created, approved and released from the radiology worklist." />;
  }
  return (
    <Card className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold">Radiology worklist</h2>
        <p className="text-sm text-muted">Live imaging orders scoped to this hospital and department.</p>
      </div>
      {orders.length === 0 ? <EmptyState title="No imaging orders" description="New orders from authorized clinical workflows appear here." /> : (
        <div className="space-y-2">
          {orders.map((order) => <div key={order.id} className="rounded-lg border p-3 text-sm"><strong>{order.order_number}</strong> · {order.patient_name} · {order.procedure_name}<span className="ml-2 text-muted">{order.status} / {order.priority}</span></div>)}
        </div>
      )}
    </Card>
  );
}
