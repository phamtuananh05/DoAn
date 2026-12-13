import type { OrderStatus } from '../types/order'

export interface AdminTransition {
  to: OrderStatus
  label: string
}

// Chuyển trạng thái quản trị viên được làm (03-api.md mục 10.2). Chỉ để hiện đúng nút;
// server vẫn kiểm tra và trả INVALID_STATUS_TRANSITION nếu đơn vừa bị đổi trạng thái.
export const ADMIN_TRANSITIONS: Record<OrderStatus, AdminTransition[]> = {
  pending: [
    { to: 'confirmed', label: 'Xác nhận đơn' },
    { to: 'cancelled', label: 'Hủy đơn' },
  ],
  confirmed: [
    { to: 'shipping', label: 'Giao hàng' },
    { to: 'cancelled', label: 'Hủy đơn' },
  ],
  shipping: [{ to: 'completed', label: 'Hoàn thành' }],
  completed: [],
  cancelled: [],
}
