// Tìm kiếm (03-api.md mục 4)
import type { Paginated } from './api'
import type { AuthorBrief, BookSummary, CategoryBrief } from './catalog'
import type { RecommendationSource } from './recommendation'

// Trạng thái 1 (ô tìm kiếm rỗng)
export interface SearchEmptySuggestions {
  // Khách hàng: 5 từ khóa gần nhất; khách vãng lai, quản trị viên: [] (khách vãng lai đọc từ trình duyệt)
  recent_keywords: string[]
  popular_keywords: string[]
  recommended_source: RecommendationSource
  recommended_books: BookSummary[]
}

// Trạng thái 2 (đang nhập); `q` 1 ký tự trả ba mảng rỗng
export interface SearchTypingSuggestions {
  books: BookSummary[]
  authors: AuthorBrief[]
  categories: Pick<CategoryBrief, 'slug' | 'name'>[]
}

export interface SearchFallback {
  source: 'cb' | 'popularity'
  results: BookSummary[]
}

// Trạng thái 3 (có kết quả) và 4 (không có kết quả)
export interface SearchResponse extends Paginated<BookSummary> {
  did_you_mean: string | null
  fallback: SearchFallback | null
  recommendations_source: Extract<RecommendationSource, 'hybrid' | 'cb' | 'popularity'> | null
  recommendations: BookSummary[]
}

export interface SearchParams {
  q: string
  category?: string
  page?: number
}
