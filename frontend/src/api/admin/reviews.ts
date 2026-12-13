import type { AdminReview, AdminReviewListParams } from '../../types/admin'
import type { Paginated } from '../../types/api'
import { apiClient } from '../client'
import { compactParams } from '../params'

// Đánh giá ở trang quản trị (03-api.md mục 10.2), gồm cả đánh giá của sách bị ẩn

export async function getAdminReviews(params: AdminReviewListParams = {}): Promise<Paginated<AdminReview>> {
  const response = await apiClient.get<Paginated<AdminReview>>('/admin/reviews', { params: compactParams(params) })
  return response.data
}

// Ẩn/hiện; server tính lại avg_rating, rating_count của sách
export async function setAdminReviewVisible(id: number, isVisible: boolean): Promise<AdminReview> {
  const response = await apiClient.patch<AdminReview>(`/admin/reviews/${id}`, { is_visible: isVisible })
  return response.data
}
