import type { OrderStatus } from '../types/order'

/**
 * Màu biểu đồ (Recharts) lấy từ token giao diện trong src/index.css: chỉ chứa var(--color-*),
 * không có mã màu. Mọi fill/stroke của biểu đồ lấy từ đây.
 */
export const CHART_COLORS = {
  bar: 'var(--color-primary)',
  grid: 'var(--color-border)',
  axis: 'var(--color-text-muted)',
  text: 'var(--color-text)',
  tooltipBackground: 'var(--color-surface)',
  cursor: 'var(--color-primary-soft)',
} as const

// Cùng màu với OrderStatusBadge
export const ORDER_STATUS_CHART_COLORS: Record<OrderStatus, string> = {
  pending: 'var(--color-warning)',
  confirmed: 'var(--color-info)',
  shipping: 'var(--color-info)',
  completed: 'var(--color-success)',
  cancelled: 'var(--color-danger)',
}
