import { AlertDialog } from "radix-ui";
import type { ReactNode } from "react";

export default function ConfirmDialog({
  open,
  onOpenChange,
  title,
  description,
  action,
  onConfirm,
  pending,
  error,
  trigger,
  children,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: string;
  action: string;
  onConfirm: () => void;
  pending: boolean;
  error: string | null;
  trigger?: ReactNode;
  children?: ReactNode;
}) {
  return (
    <AlertDialog.Root open={open} onOpenChange={onOpenChange}>
      {trigger && <AlertDialog.Trigger asChild>{trigger}</AlertDialog.Trigger>}
      <AlertDialog.Portal>
        <AlertDialog.Overlay className="fixed inset-0 bg-black/30" />
        <AlertDialog.Content
          {...(description === undefined && { "aria-describedby": undefined })}
          className="fixed top-1/4 left-1/2 w-96 -translate-x-1/2 border border-line bg-white p-4"
        >
          <AlertDialog.Title className="mb-3 text-lg font-semibold">{title}</AlertDialog.Title>
          {description && (
            <AlertDialog.Description className="mb-3">{description}</AlertDialog.Description>
          )}
          {children}
          {error && <p className="mb-3 text-red-600">{error}</p>}
          <div className="flex justify-end gap-2">
            <AlertDialog.Cancel className="rounded-sm border border-line px-3 py-1">
              Cancel
            </AlertDialog.Cancel>
            <button
              type="button"
              disabled={pending}
              onClick={onConfirm}
              className="rounded-sm bg-accent px-3 py-1 text-white disabled:opacity-50"
            >
              {action}
            </button>
          </div>
        </AlertDialog.Content>
      </AlertDialog.Portal>
    </AlertDialog.Root>
  );
}
