import type { PopularType, RecommendationList } from '../types/recommendation'
import { apiClient } from './client'

// Gợi ý (03-api.md mục 9). Các API này không ghi hành vi.

// Danh sách id dạng "1,4,7"; rỗng thì không gửi tham số (server hiểu là chưa chọn / giỏ rỗng)
function idList(ids: number[] | undefined): string | undefined {
  return ids && ids.length > 0 ? ids.join(',') : undefined
}

// "Dành cho bạn", 12 sách. Khách vãng lai gửi thể loại quan tâm lưu trên trình duyệt; khách hàng không gửi.
export async function getHomeRecommendations(categoryIds?: number[]): Promise<RecommendationList> {
  const response = await apiClient.get<RecommendationList>('/recommendations/home', {
    params: { category_ids: idList(categoryIds) },
  })
  return response.data
}

// "Bán chạy" (bestseller) hoặc "Đánh giá cao" (top_rated), 12 sách
export async function getPopularRecommendations(type: PopularType): Promise<RecommendationList> {
  const response = await apiClient.get<RecommendationList>('/recommendations/popular', { params: { type } })
  return response.data
}

// "Có thể bạn cần thêm" ở giỏ hàng. Khách vãng lai gửi id sách trong giỏ trên trình duyệt;
// khách hàng không gửi (server đọc giỏ của tài khoản).
export async function getCartRecommendations(bookIds?: number[]): Promise<RecommendationList> {
  const response = await apiClient.get<RecommendationList>('/recommendations/cart', {
    params: { book_ids: idList(bookIds) },
  })
  return response.data
}

// "Sách tương tự" (CB), tối đa 8 sách
export async function getSimilarBooks(slug: string): Promise<RecommendationList> {
  const response = await apiClient.get<RecommendationList>(`/books/${encodeURIComponent(slug)}/similar`)
  return response.data
}

// "Người đọc sách này cũng thích" (CF sách – sách, dự phòng CB), tối đa 8 sách
export async function getAlsoLikedBooks(slug: string): Promise<RecommendationList> {
  const response = await apiClient.get<RecommendationList>(`/books/${encodeURIComponent(slug)}/also-liked`)
  return response.data
}
