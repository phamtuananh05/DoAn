import type { ReactNode } from 'react'
import { formatChangePercent } from '../../lib/format'
import type { StatsMetric } from '../../types/admin'

function changeClass(value: number | null): string {
  if (value === null || value === 0) return 'text-text-muted'
  return value > 0 ? 'text-success' : 'text-danger'
}

/**
 * Ô số liệu: giá trị kỳ đang xem, kỳ trước và % thay đổi.
 * Không truyền `metric` (ví dụ số sách đang bán) thì chỉ hiện giá trị.
 */
export function StatCard({
  label,
  value,
  metric,
  format,
}: {
  label: string
  value: number
  metric?: StatsMetric
  format: (value: number) => ReactNode
}) {
  return (
    <div className="flex flex-col gap-1 rounded-card border border-border bg-surface p-4">
      <p className="text-sm text-text-muted">{label}</p>
      <p className="text-2xl font-semibold text-text">{format(value)}</p>
      {metric && (
        <p className="flex flex-wrap items-baseline gap-x-2 text-sm">
          <span
            className={`font-medium ${changeClass(metric.change_percent)}`}
            title={metric.change_percent === null ? 'Kỳ trước bằng 0' : undefined}
          >
            {formatChangePercent(metric.change_percent)}
          </span>
          <span className="text-text-muted">Kỳ trước: {format(metric.previous)}</span>
        </p>
      )}
    </div>
  )
}
