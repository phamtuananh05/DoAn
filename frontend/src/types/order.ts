// Đặt hàng và đơn hàng (03-api.md mục 7)
import type { CartLine } from './cart'

export type OrderStatus = 'pending' | 'confirmed' | 'shipping' | 'completed' | 'cancelled'

export interface OrderItem {
  book_id: number
  book_title: string
  unit_price: number
  quantity: number
  line_total: number
  // null khi sách đã bị ẩn: hiển thị tên sách không có liên kết
  book_slug: string | null
  cover_image: string | null
}

export interface OrderDetail {
  code: string
  status: OrderStatus
  recipient_name: string
  recipient_phone: string
  shipping_address: string
  note: string
  payment_method: 'COD'
  subtotal: number
  shipping_fee: number
  total_amount: number
  created_at: string
  completed_at: string | null
  cancelled_at: string | null
  items: OrderItem[]
}

export interface OrderListItem {
  code: string
  status: OrderStatus
  created_at: string
  total_amount: number
  total_quantity: number
  items: OrderItem[]
}

export interface CheckoutSummary {
  items: CartLine[]
  subtotal: number
  shipping_fee: number
  total_amount: number
  recipient_name: string
  recipient_phone: string
  shipping_address: string
}

export interface PlaceOrderPayload {
  recipient_name: string
  recipient_phone: string
  shipping_address: string
  note?: string | null
}
