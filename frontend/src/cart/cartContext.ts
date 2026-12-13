import { createContext } from 'react'
import type { BookSummary } from '../types/catalog'

// Kết quả thêm vào giỏ, gộp hai nhánh (khách vãng lai: localStorage; khách hàng: API)
export type AddToCartResult =
  | { ok: true }
  // BR04: vượt tồn kho thì báo, không tự cắt số lượng
  | { ok: false; reason: 'OUT_OF_STOCK'; available: number; inCart: number }
  | { ok: false; reason: 'BOOK_UNAVAILABLE' | 'CART_FULL' | 'STORAGE_ERROR' | 'INVALID_QUANTITY' }
  | { ok: false; reason: 'ERROR'; error: unknown }

export interface CartContextValue {
  // Số đầu sách trong giỏ (số dòng), hiện ở huy hiệu trên header
  count: number
  refreshCount: () => void
  addToCart: (book: Pick<BookSummary, 'id' | 'stock'>, quantity: number) => Promise<AddToCartResult>
}

export const CartContext = createContext<CartContextValue | null>(null)
