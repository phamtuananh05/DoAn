import type { Paginated } from '../types/api'
import type { CheckoutSummary, OrderDetail, OrderListItem, OrderStatus, PlaceOrderPayload } from '../types/order'
import { invalidateRecommendations } from '../recommendations/cache'
import { apiClient } from './client'

// Đặt hàng và đơn hàng của khách hàng (03-api.md mục 7)

// Giỏ hàng, phí vận chuyển, tổng tiền và thông tin nhận hàng mặc định từ hồ sơ
export async function getCheckoutSummary(): Promise<CheckoutSummary> {
  const response = await apiClient.get<CheckoutSummary>('/checkout/summary')
  return response.data
}

// Đặt hàng từ giỏ hàng (COD); lỗi: CART_EMPTY, BOOK_UNAVAILABLE, OUT_OF_STOCK, VALIDATION_ERROR
export async function placeOrder(payload: PlaceOrderPayload): Promise<OrderDetail> {
  const response = await apiClient.post<OrderDetail>('/orders', payload)
  // Sách vừa mua bị loại ở mọi danh sách gợi ý
  invalidateRecommendations('all')
  return response.data
}

export interface OrderListParams {
  status?: OrderStatus
  page?: number
}

export async function getOrders(params: OrderListParams = {}): Promise<Paginated<OrderListItem>> {
  const cleaned = Object.fromEntries(Object.entries(params).filter(([, value]) => value !== undefined))
  const response = await apiClient.get<Paginated<OrderListItem>>('/orders', { params: cleaned })
  return response.data
}

export async function getOrder(code: string): Promise<OrderDetail> {
  const response = await apiClient.get<OrderDetail>(`/orders/${encodeURIComponent(code)}`)
  return response.data
}

// Chỉ hủy được đơn `pending` (BR09); trạng thái khác trả 400 CANNOT_CANCEL
export async function cancelOrder(code: string): Promise<OrderDetail> {
  const response = await apiClient.post<OrderDetail>(`/orders/${encodeURIComponent(code)}/cancel`)
  // Hủy đơn có thể xóa hành vi `purchase`: sách lại được gợi ý
  invalidateRecommendations('all')
  return response.data
}
