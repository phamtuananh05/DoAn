// Đánh giá (03-api.md mục 3, 8)

// Một đánh giá đang hiển thị của sách (GET /api/books/{slug}/reviews); không có email người viết
export interface Review {
  id: number
  user_name: string
  rating: number
  comment: string
  created_at: string
  updated_at: string
}

// Tạo đánh giá gửi đủ hai trường; sửa đánh giá gửi một hoặc cả hai
export interface ReviewPayload {
  rating?: number
  comment?: string
}
