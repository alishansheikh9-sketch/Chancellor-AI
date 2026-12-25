import React, { useEffect, useId, useRef } from 'react';

/**
 * Native <dialog> modal following modern-web-guidance `dialog` best practices:
 * - Opened via showModal() for native inert backdrop, Esc dismiss & focus return.
 * - Safe action (Cancel) receives autoFocus on destructive confirmations.
 * - Never adds redundant role="dialog" or aria-modal.
 */
export default function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = 'Confirm',
  cancelLabel = 'Cancel',
  destructive = false,
  onConfirm,
  onCancel,
}) {
  const dialogRef = useRef(null);
  const titleId = useId();

  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (open && !dlg.open) {
      dlg.showModal();
    } else if (!open && dlg.open) {
      dlg.close();
    }
  }, [open]);

  return (
    <dialog
      ref={dialogRef}
      className="glass-dialog"
      aria-labelledby={titleId}
      onCancel={(e) => {
        e.preventDefault();
        onCancel?.();
      }}
    >
      <div className="glass-dialog-body">
        <h2 id={titleId} className="glass-dialog-title">
          {title}
        </h2>
        <p className="glass-dialog-text">{message}</p>
        <div className="glass-dialog-actions">
          <button
            type="button"
            className="btn-secondary"
            autoFocus
            onClick={() => onCancel?.()}
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            className={destructive ? 'btn-danger' : 'btn-primary'}
            style={{ width: 'auto', minWidth: '110px' }}
            onClick={() => onConfirm?.()}
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </dialog>
  );
}
