// Yêu thích (03-api.md mục 6)
import type { BookSummary } from './catalog'

// POST /api/wishlist trả 201 (thêm mới) hoặc 200 (đã có), cùng định dạng
export interface WishlistAddResponse {
  book: BookSummary
}
