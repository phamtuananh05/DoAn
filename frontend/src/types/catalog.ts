// Danh mục sách (03-api.md mục 3)

export interface AuthorBrief {
  id: number
  name: string
}

export interface CategoryBrief {
  id: number
  name: string
  slug: string
}

export interface PublisherBrief {
  id: number
  name: string
}

// Định dạng sách chung, dùng cho mọi danh sách sách (kể cả gợi ý)
export interface BookSummary {
  id: number
  slug: string
  title: string
  authors: AuthorBrief[]
  cover_image: string | null
  price: number
  stock: number
  avg_rating: number
  rating_count: number
  sold_count: number
}

export interface MyReview {
  id: number
  rating: number
  comment: string
  is_visible: boolean
  created_at: string
  updated_at: string
}

export interface BookDetail extends BookSummary {
  description: string
  publisher: PublisherBrief
  categories: CategoryBrief[]
  publish_year: number | null
  pages: number | null
  is_in_wishlist: boolean
  can_review: boolean
  my_review: MyReview | null
}

// Năm giá trị sắp xếp của GET /api/books (03-api.md mục 3)
export type BookOrdering = '-created_at' | 'price' | '-price' | '-sold_count' | '-avg_rating'

// Tham số lọc của GET /api/books. Giá trị bộ lọc lấy nguyên từ URL dạng chuỗi;
// server kiểm tra và trả 400 VALIDATION_ERROR theo tên tham số nếu sai.
export interface BookListParams {
  q?: string
  category?: string
  author?: string
  publisher?: string
  min_price?: string
  max_price?: string
  in_stock?: string
  ordering?: string
  page?: number
  page_size?: number
}
