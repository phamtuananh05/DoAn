import type { MyReview } from '../types/catalog'
import type { ReviewPayload } from '../types/review'
import { invalidateRecommendations } from '../recommendations/cache'
import { apiClient } from './client'

// Đánh giá (03-api.md mục 8). Kết quả cùng định dạng `my_review` của chi tiết sách.

export async function createReview(slug: string, payload: ReviewPayload): Promise<MyReview> {
  const response = await apiClient.post<MyReview>(`/books/${encodeURIComponent(slug)}/reviews`, payload)
  invalidateRecommendations('user')
  return response.data
}

export async function updateReview(id: number, payload: ReviewPayload): Promise<MyReview> {
  const response = await apiClient.patch<MyReview>(`/reviews/${id}`, payload)
  invalidateRecommendations('user')
  return response.data
}
