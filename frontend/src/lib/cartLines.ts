import type { CartLine } from '../types/cart'

// Dòng có vấn đề thì không đặt hàng được (POST /api/orders từ chối cả giỏ):
// sách ngừng bán, hoặc số lượng vượt tồn kho (giỏ không giữ hàng, tồn kho có thể giảm sau khi thêm)
export function lineProblem(line: CartLine): 'UNAVAILABLE' | 'OUT_OF_STOCK' | null {
  if (!line.is_available) return 'UNAVAILABLE'
  if (line.quantity > line.stock) return 'OUT_OF_STOCK'
  return null
}
