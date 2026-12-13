import type { Blocker } from 'react-router'
import { ConfirmDialog } from '../ui/ConfirmDialog'

// Hộp hỏi khi rời trang có thay đổi chưa lưu (dùng với useUnsavedChangesWarning)
export function UnsavedChangesDialog({ blocker }: { blocker: Blocker }) {
  if (blocker.state !== 'blocked') return null
  return (
    <ConfirmDialog
      title="Rời trang mà không lưu?"
      description="Các thay đổi chưa lưu sẽ bị mất."
      confirmLabel="Rời trang"
      cancelLabel="Ở lại"
      onConfirm={() => blocker.proceed()}
      onCancel={() => blocker.reset()}
    />
  )
}
