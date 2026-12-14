// Gợi ý (03-api.md mục 9)
import type { BookSummary } from './catalog'

// Phương pháp thực tế đã dùng; dùng để kiểm thử, demo và chọn mô tả hiển thị cho khối gợi ý
export type RecommendationSource = 'hybrid' | 'cb' | 'cf' | 'preference' | 'popularity'

export interface RecommendationList {
  source: RecommendationSource
  results: BookSummary[]
}

export type PopularType = 'bestseller' | 'top_rated'
