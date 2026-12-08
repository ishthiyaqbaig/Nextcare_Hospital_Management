import { useEffect } from "react";
import { AlertCircle, Inbox, Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useI18n } from "@/lib/i18n/translations";

export function LoadingState({ message }: { message?: string }) {
  const { t } = useI18n();
  return (
    <Card className="flex items-center gap-3 text-sm text-muted">
      <Loader2 className="h-4 w-4 animate-spin text-primary" aria-hidden="true" />
      <span>{message ?? t("loadingDefault")}</span>
    </Card>
  );
}

export function EmptyState({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <Card className="flex flex-col items-start gap-2">
      <div className="flex items-center gap-2 text-ink font-semibold">
        <Inbox className="h-4 w-4 text-muted" aria-hidden="true" />
        <span>{title}</span>
      </div>
      <p className="text-sm text-muted">{description}</p>
    </Card>
  );
}

export function ErrorState({
  title,
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  const { t } = useI18n();
  return (
    <Card
      role="alert"
      className="border-red-300 bg-red-50 text-red-900 dark:bg-red-950 dark:text-red-200 space-y-2"
    >
      <div className="flex items-center gap-2 font-semibold">
        <AlertCircle className="h-4 w-4" aria-hidden="true" />
        <span>{title ?? t("errorDefaultTitle")}</span>
      </div>
      <p className="text-sm">{message}</p>
      {onRetry && (
        <Button type="button" variant="secondary" onClick={onRetry}>
          {t("tryAgain")}
        </Button>
      )}
    </Card>
  );
}

export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel,
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: string;
  message: string;
  confirmLabel?: string;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const { t } = useI18n();
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onCancel();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onCancel]);

  if (!open) return null;
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dialog-title"
      className="fixed inset-0 z-50 grid place-items-center bg-black/50 p-4"
    >
      <Card className="max-w-md w-full space-y-4">
        <h2 id="confirm-dialog-title" className="text-lg font-semibold">
          {title}
        </h2>
        <p className="text-sm text-muted">{message}</p>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onCancel}>
            {t("cancel")}
          </Button>
          <Button type="button" onClick={onConfirm}>
            {confirmLabel ?? t("confirm")}
          </Button>
        </div>
      </Card>
    </div>
  );
}
