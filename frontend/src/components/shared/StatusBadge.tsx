import { cn } from "@/lib/utils";

const TONE_MAP: Record<string, string> = {
  ok: "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950 dark:text-emerald-200",
  warn: "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950 dark:text-amber-200",
  error: "bg-red-50 text-red-800 border-red-200 dark:bg-red-950 dark:text-red-200",
  neutral: "bg-canvas text-ink border-line",
};

export interface StatusBadgeProps {
  label: string;
  tone?: "ok" | "warn" | "error" | "neutral";
  className?: string;
}

export function StatusBadge({
  label,
  tone = "neutral",
  className,
}: StatusBadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold",
        TONE_MAP[tone],
        className,
      )}
    >
      {label}
    </span>
  );
}
