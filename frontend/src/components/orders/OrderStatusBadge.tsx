import { ORDER_STATUS_LABELS } from '../../lib/format'
import type { OrderStatus } from '../../types/order'

const STATUS_CLASSES: Record<OrderStatus, string> = {
  pending: 'bg-warning-soft text-warning',
  confirmed: 'bg-info-soft text-info',
  shipping: 'bg-info-soft text-info',
  completed: 'bg-success-soft text-success',
  cancelled: 'bg-danger-soft text-danger',
}

// Nhãn trạng thái đơn bằng tiếng Việt, màu theo trạng thái
export function OrderStatusBadge({ status }: { status: OrderStatus }) {
  return (
    <span
      className={`inline-flex w-fit items-center rounded-full px-2.5 py-0.5 text-sm font-medium whitespace-nowrap ${STATUS_CLASSES[status]}`}
    >
      {ORDER_STATUS_LABELS[status]}
    </span>
  )
}
