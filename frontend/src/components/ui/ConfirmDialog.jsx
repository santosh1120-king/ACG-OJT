import Button from './Button';
import Modal from './Modal';

/** Ask before anything destructive or hard to undo. `tone="danger"` styles the confirm button red. */
export default function ConfirmDialog({
  open, onClose, onConfirm, title, message, confirmLabel = 'Confirm', cancelLabel = 'Cancel', tone = 'danger', loading = false, children,
}) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={title}
      size="sm"
      dismissible={!loading}
      footer={(
        <>
          <Button variant="secondary" onClick={onClose} disabled={loading}>{cancelLabel}</Button>
          <Button variant={tone === 'danger' ? 'danger' : 'primary'} onClick={onConfirm} loading={loading} data-autofocus>
            {confirmLabel}
          </Button>
        </>
      )}
    >
      {message ? <p className="text-body text-ink-2">{message}</p> : null}
      {children}
    </Modal>
  );
}
