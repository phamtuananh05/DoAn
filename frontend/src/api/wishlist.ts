import type { Paginated } from '../types/api'
import type { BookSummary } from '../types/catalog'
import type { WishlistAddResponse } from '../types/wishlist'
import { invalidateRecommendations } from '../recommendations/cache'
import { apiClient } from './client'

// Yêu thích (03-api.md mục 6), chỉ cho khách hàng đã đăng nhập

// Mới thêm đứng trước; sách bị ẩn không được trả về
export async function getWishlist(page?: number): Promise<Paginated<BookSummary>> {
  const response = await apiClient.get<Paginated<BookSummary>>('/wishlist', { params: page ? { page } : undefined })
  return response.data
}

// Idempotent: đã có trong danh sách thì server bỏ qua
export async function addToWishlist(bookId: number): Promise<WishlistAddResponse> {
  const response = await apiClient.post<WishlistAddResponse>('/wishlist', { book_id: bookId })
  invalidateRecommendations('user')
  return response.data
}

// Trả 204 kể cả khi sách chưa có trong danh sách
export async function removeFromWishlist(bookId: number): Promise<void> {
  await apiClient.delete(`/wishlist/${bookId}`)
  invalidateRecommendations('user')
}
