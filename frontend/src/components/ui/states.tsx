import type { ReactNode } from 'react'
import { errorMessage } from '../../lib/apiMessages'
import { AlertIcon, BookIcon } from '../icons'
import { Button } from './Button'

// Khung xám nhấp nháy giữ chỗ khi đang tải
export function Skeleton({ className = '' }: { className?: string }) {
  return <div aria-hidden="true" className={`animate-pulse rounded-control bg-surface-muted ${className}`} />
}

// Trạng thái rỗng: biểu tượng, tiêu đề, một câu giải thích, một hành động
export function EmptyState({
  title,
  description,
  action,
  icon,
}: {
  title: string
  description?: ReactNode
  action?: ReactNode
  icon?: ReactNode
}) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-card border border-dashed border-border-strong bg-surface px-6 py-12 text-center">
      <span className="flex h-12 w-12 items-center justify-center rounded-full bg-primary-soft text-primary">
        {icon ?? <BookIcon width={24} height={24} />}
      </span>
      <h2 className="text-lg font-semibold text-text">{title}</h2>
      {description && <p className="max-w-md text-text-muted">{description}</p>}
      {action && <div className="mt-1">{action}</div>}
    </div>
  )
}

// Trạng thái lỗi khi tải dữ liệu: thông báo + nút "Thử lại"
export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <div
      role="alert"
      className="flex flex-col items-center gap-3 rounded-card border border-danger/30 bg-danger-soft px-6 py-10 text-center"
    >
      <AlertIcon width={28} height={28} className="text-danger" />
      <p className="font-medium text-danger">{errorMessage(error)}</p>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          Thử lại
        </Button>
      )}
    </div>
  )
}
