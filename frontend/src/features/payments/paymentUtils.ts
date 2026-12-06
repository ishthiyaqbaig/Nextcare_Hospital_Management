import type { PaymentMethod, PaymentStatus } from "./api";

export const PAYMENT_SELECT_CLASS =
  "min-h-11 rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none";

export const PAYMENT_INPUT_CLASS =
  "w-full min-h-11 rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink placeholder:text-muted focus:border-accent focus:outline-none";

export function isInvoicePayable(status: string, balanceDue: string | number): boolean {
  return (status === "final" || status === "part_paid") && Number(balanceDue) > 0;
}

export function triggerBlobDownload(blob: Blob, filename: string): void {
  if (typeof window === "undefined" || typeof window.URL?.createObjectURL !== "function") {
    return;
  }
  const objectUrl = window.URL.createObjectURL(blob);
  try {
    const link = document.createElement("a");
    link.href = objectUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
  } finally {
    if (typeof window.URL?.revokeObjectURL === "function") {
      window.setTimeout(() => window.URL.revokeObjectURL(objectUrl), 1000);
    }
  }
}

export function paymentStatusTone(
  status: PaymentStatus,
): "ok" | "warn" | "error" | "neutral" {
  if (status === "completed") return "ok";
  if (status === "pending") return "warn";
  if (status === "failed" || status === "reversed") return "error";
  return "neutral";
}

export function paymentMethodLabel(method: PaymentMethod): string {
  if (method === "upi") return "UPI";
  if (method === "card") return "Card";
  return "Cash";
}

export function formatIstDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return `${new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(parsed)} IST`;
}
