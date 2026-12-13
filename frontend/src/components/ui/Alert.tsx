import type { ReactNode } from 'react'
import { AlertIcon, CheckIcon } from '../icons'

export type AlertVariant = 'error' | 'warning' | 'success' | 'info'

const VARIANT_CLASSES: Record<AlertVariant, string> = {
  error: 'border-danger/30 bg-danger-soft text-danger',
  warning: 'border-warning/30 bg-warning-soft text-warning',
  success: 'border-success/30 bg-success-soft text-success',
  info: 'border-info/30 bg-info-soft text-info',
}

// Thông báo trong trang: lỗi đọc ngay (role="alert"), loại khác đọc khi rảnh (role="status")
export function Alert({
  variant = 'error',
  children,
  className = '',
}: {
  variant?: AlertVariant
  children: ReactNode
  className?: string
}) {
  return (
    <div
      role={variant === 'error' ? 'alert' : 'status'}
      className={`flex items-start gap-2 rounded-control border px-3 py-2.5 text-sm ${VARIANT_CLASSES[variant]} ${className}`}
    >
      {variant === 'success' ? (
        <CheckIcon className="mt-0.5 shrink-0" width={16} height={16} />
      ) : (
        <AlertIcon className="mt-0.5 shrink-0" width={16} height={16} />
      )}
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  )
}
