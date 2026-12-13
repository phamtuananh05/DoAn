import type { Cart, CartMergeItem } from '../types/cart'
import { apiClient } from './client'

// Gộp giỏ khách vãng lai vào tài khoản sau khi đăng nhập (03-api.md mục 5)
export async function mergeCart(items: CartMergeItem[]): Promise<Cart> {
  const response = await apiClient.post<Cart>('/cart/merge', { items })
  return response.data
}
