import type { Cart, CartMergeItem } from '../types/cart'
import { invalidateRecommendations } from '../recommendations/cache'
import { apiClient } from './client'

// Giỏ hàng của khách hàng đã đăng nhập (03-api.md mục 5); khách vãng lai dùng lib/guestStorage

export async function getCart(): Promise<Cart> {
  const response = await apiClient.get<Cart>('/cart')
  return response.data
}

// Đã có thì cộng dồn; vượt tồn kho trả 400 OUT_OF_STOCK (details: available, in_cart)
export async function addCartItem(bookId: number, quantity: number): Promise<Cart> {
  const response = await apiClient.post<Cart>('/cart/items', { book_id: bookId, quantity })
  invalidateRecommendations('user')
  return response.data
}

export async function updateCartItem(bookId: number, quantity: number): Promise<Cart> {
  const response = await apiClient.patch<Cart>(`/cart/items/${bookId}`, { quantity })
  return response.data
}

export async function removeCartItem(bookId: number): Promise<void> {
  await apiClient.delete(`/cart/items/${bookId}`)
  invalidateRecommendations('user')
}

// Gộp giỏ khách vãng lai vào tài khoản sau khi đăng nhập
export async function mergeCart(items: CartMergeItem[]): Promise<Cart> {
  const response = await apiClient.post<Cart>('/cart/merge', { items })
  invalidateRecommendations('user')
  return response.data
}
