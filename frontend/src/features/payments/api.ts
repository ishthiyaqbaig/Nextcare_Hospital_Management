import { apiRequest } from "@/lib/api/client";

export type PaymentMethod = "cash" | "card" | "upi";
export type PaymentStatus =
  | "completed"
  | "pending"
  | "reversed"
  | "refunded"
  | "failed";

export interface PaymentRecord {
  id: string;
  payment_number: string;
  receipt_number: string;
  invoice_id: string;
  invoice_number: string;
  invoice_status: string;
  invoice_balance_due: string;
  patient_id: string;
  uhid_label: string | null;
  payment_method: PaymentMethod;
  amount: string;
  currency: string;
  transaction_reference: string;
  status: PaymentStatus;
  invoice_net_amount_snapshot: string;
  invoice_balance_before: string;
  invoice_balance_after: string;
  notes: string;
  recorded_by_id: string;
  recorded_by_name: string;
  paid_at: string;
  created_at: string;
}

export interface MethodCollectionTotal {
  amount: string;
  count: number;
}

export interface CollectionsSummary {
  timezone: string;
  from_date: string;
  to_date: string;
  currency: string;
  total_collected: string;
  payment_count: number;
  methods: {
    cash: MethodCollectionTotal;
    card: MethodCollectionTotal;
    upi: MethodCollectionTotal;
  };
  refund_adjusted: boolean;
  note: string;
}

export interface PaginatedPaymentResult {
  items: PaymentRecord[];
  totalCount: number;
}

function makeQuery(params: Record<string, string | undefined>): string {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v.trim() !== "") {
      qs.set(k, v.trim());
    }
  }
  const encoded = qs.toString();
  return encoded ? `?${encoded}` : "";
}

export async function listPaymentsPage(filters?: {
  invoice_id?: string;
  invoice_number?: string;
  patient_id?: string;
  uhid?: string;
  payment_number?: string;
  payment_method?: string;
  status?: string;
  from?: string;
  to?: string;
  search?: string;
  page?: string;
  page_size?: string;
}): Promise<PaginatedPaymentResult> {
  const qs = makeQuery({
    invoice_id: filters?.invoice_id,
    invoice_number: filters?.invoice_number,
    patient_id: filters?.patient_id,
    uhid: filters?.uhid,
    payment_number: filters?.payment_number,
    payment_method: filters?.payment_method,
    status: filters?.status,
    from: filters?.from,
    to: filters?.to,
    search: filters?.search,
    page: filters?.page,
    page_size: filters?.page_size ?? "50",
  });
  const res = await apiRequest<PaymentRecord[]>(`/payments/${qs}`);
  const pagination = res.meta?.pagination;
  const totalCount =
    pagination && typeof pagination.count === "number"
      ? pagination.count
      : res.data.length;
  return { items: res.data, totalCount };
}

export async function recordPayment(
  payload: {
    invoice_id: string;
    amount: string;
    payment_method: PaymentMethod;
    transaction_reference?: string;
    notes?: string;
    patient_id?: string;
  },
  idempotencyKey: string,
): Promise<PaymentRecord> {
  const res = await apiRequest<PaymentRecord>("/payments/", {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function getCollectionsSummary(params?: {
  date?: string;
  from?: string;
  to?: string;
}): Promise<CollectionsSummary> {
  const qs = makeQuery({
    date: params?.date,
    from: params?.from,
    to: params?.to,
  });
  const res = await apiRequest<CollectionsSummary>(
    `/payments/collections/summary/${qs}`,
  );
  return res.data;
}

export async function downloadPaymentReceiptPdf(
  paymentId: string,
  download = true,
): Promise<Blob> {
  const base = import.meta.env.VITE_API_BASE_URL || "/api/v1";
  const qs = download ? "?download=1" : "";
  const response = await fetch(`${base}/payments/${paymentId}/receipt/pdf/${qs}`, {
    method: "GET",
    headers: { Accept: "application/pdf" },
    credentials: "include",
  });
  if (!response.ok) {
    const errPayload = await response.json().catch(() => ({
      error: { message: `Unable to download receipt PDF (HTTP ${response.status}).` },
    }));
    throw errPayload;
  }
  return await response.blob();
}
