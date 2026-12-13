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
