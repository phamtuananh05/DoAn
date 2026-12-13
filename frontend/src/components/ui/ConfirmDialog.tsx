import type { ReactNode } from 'react'
import { Button } from './Button'
import { Modal } from './Modal'

// Hộp xác nhận thao tác khó hoàn tác (ví dụ hủy đơn). Đang xử lý thì không đóng được.
export function ConfirmDialog({
  title,
  description,
  confirmLabel,
  cancelLabel = 'Không',
  loading = false,
  loadingText,
  onConfirm,
  onCancel,
  children,
}: {
  title: string
  description?: ReactNode
  confirmLabel: string
  cancelLabel?: string
  loading?: boolean
  loadingText?: string
  onConfirm: () => void
  onCancel: () => void
  children?: ReactNode
}) {
  function handleClose() {
    if (!loading) onCancel()
  }

  return (
    <Modal
      title={title}
      description={description}
      onClose={handleClose}
      footer={
        <>
          <Button variant="secondary" onClick={handleClose} disabled={loading}>
            {cancelLabel}
          </Button>
          <Button variant="danger" onClick={onConfirm} loading={loading} loadingText={loadingText}>
            {confirmLabel}
          </Button>
        </>
      }
    >
      {children}
    </Modal>
  )
}
