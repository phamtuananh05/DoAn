import type { WishlistAddResponse } from '../types/wishlist'
import { apiClient } from './client'

// Yêu thích (03-api.md mục 6), chỉ cho khách hàng đã đăng nhập

// Idempotent: đã có trong danh sách thì server bỏ qua
export async function addToWishlist(bookId: number): Promise<WishlistAddResponse> {
  const response = await apiClient.post<WishlistAddResponse>('/wishlist', { book_id: bookId })
  return response.data
}

// Trả 204 kể cả khi sách chưa có trong danh sách
export async function removeFromWishlist(bookId: number): Promise<void> {
  await apiClient.delete(`/wishlist/${bookId}`)
}
