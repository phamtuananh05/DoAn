// Giỏ hàng (03-api.md mục 5)
import type { BookSummary } from './catalog'

export interface CartLine {
  book: BookSummary
  quantity: number
  line_total: number
  is_available: boolean
  stock: number
}

export interface Cart {
  items: CartLine[]
  subtotal: number
}

// Phần tử gửi lên POST /api/cart/merge; giỏ khách vãng lai lưu đúng dạng này
export interface CartMergeItem {
  book_id: number
  quantity: number
}

export type GuestCartItem = CartMergeItem
