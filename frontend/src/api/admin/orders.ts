import type { AdminOrder, AdminOrderDetail, AdminOrderListParams } from '../../types/admin'
import type { Paginated } from '../../types/api'
import type { OrderStatus } from '../../types/order'
import { apiClient } from '../client'
import { compactParams } from '../params'

// Đơn hàng ở trang quản trị (03-api.md mục 10.2)

export async function getAdminOrders(params: AdminOrderListParams = {}): Promise<Paginated<AdminOrder>> {
  const response = await apiClient.get<Paginated<AdminOrder>>('/admin/orders', { params: compactParams(params) })
  return response.data
}

export async function getAdminOrder(code: string): Promise<AdminOrderDetail> {
  const response = await apiClient.get<AdminOrderDetail>(`/admin/orders/${encodeURIComponent(code)}`)
  return response.data
}

// Chuyển không hợp lệ (kể cả đơn vừa bị đổi trạng thái) trả 400 INVALID_STATUS_TRANSITION, details = {from, to}
export async function updateAdminOrderStatus(code: string, status: OrderStatus): Promise<AdminOrderDetail> {
  const response = await apiClient.patch<AdminOrderDetail>(`/admin/orders/${encodeURIComponent(code)}/status`, {
    status,
  })
  return response.data
}
