import { useId, useState, type ReactNode } from 'react'
import { ErrorState, Skeleton } from '../ui/states'

type View = 'chart' | 'table'

const VIEW_LABELS: Record<View, string> = { chart: 'Biểu đồ', table: 'Bảng' }

/**
 * Khối biểu đồ của bảng điều khiển: tiêu đề, nút chuyển "Biểu đồ / Bảng" (bảng số liệu đọc được
 * bằng trình đọc màn hình), trạng thái tải/rỗng/lỗi riêng nên một khối lỗi không làm hỏng cả trang.
 * Mặc định xem biểu đồ; lựa chọn giữ trong state của khối.
 */
export function ChartPanel({
  title,
  description,
  actions,
  loading,
  error,
  onRetry,
  empty,
  chart,
  table,
}: {
  title: string
  description?: ReactNode
  // Điều khiển thêm của khối (ví dụ Theo ngày / Theo tháng)
  actions?: ReactNode
  loading: boolean
  error: unknown
  onRetry: () => void
  // Nội dung khi không có số liệu; null là có số liệu
  empty: ReactNode
  chart: () => ReactNode
  table: () => ReactNode
}) {
  const [view, setView] = useState<View>('chart')
  const headingId = useId()

  let body: ReactNode
  if (error) body = <ErrorState error={error} onRetry={onRetry} />
  else if (loading) body = <Skeleton className="h-64 w-full" />
  else if (empty) body = empty
  else body = view === 'chart' ? chart() : table()

  return (
    <section
      aria-labelledby={headingId}
      aria-busy={loading || undefined}
      className="flex min-w-0 flex-col gap-4 rounded-card border border-border bg-surface p-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h2 id={headingId} className="text-lg font-semibold text-text">
            {title}
          </h2>
          {description && <p className="text-sm text-text-muted">{description}</p>}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {actions}
          <SegmentedButtons
            label={`Cách xem ${title.toLowerCase()}`}
            options={(['chart', 'table'] as const).map((value) => ({ value, label: VIEW_LABELS[value] }))}
            value={view}
            onChange={setView}
          />
        </div>
      </div>
      {body}
    </section>
  )
}

// Nhóm nút chọn một (aria-pressed), dùng cho Biểu đồ/Bảng, Theo ngày/Theo tháng, khoảng thời gian có sẵn
export function SegmentedButtons<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string
  options: { value: T; label: string; disabled?: boolean; title?: string }[]
  value: T | null
  onChange: (value: T) => void
}) {
  return (
    <div role="group" aria-label={label} className="inline-flex overflow-hidden rounded-control border border-border-strong">
      {options.map((option) => {
        const active = option.value === value
        return (
          <button
            key={option.value}
            type="button"
            aria-pressed={active}
            disabled={option.disabled}
            title={option.title}
            onClick={() => onChange(option.value)}
            className={`min-h-9 px-3 text-sm font-medium whitespace-nowrap not-first:border-l not-first:border-border-strong disabled:cursor-not-allowed disabled:opacity-50 ${
              active ? 'bg-primary text-on-primary' : 'bg-surface text-text hover:bg-surface-muted'
            }`}
          >
            {option.label}
          </button>
        )
      })}
    </div>
  )
}
