import type { RecommendationSource } from '../types/recommendation'

// Câu mô tả dưới tiêu đề khối gợi ý, cho người dùng biết vì sao thấy các sách này (03-api.md mục 9)
const SOURCE_DESCRIPTIONS: Record<RecommendationSource, string> = {
  hybrid: 'Dựa trên những sách bạn đã xem, mua và đánh giá',
  cb: 'Dựa trên nội dung những sách bạn quan tâm',
  cf: 'Từ những độc giả có cùng sở thích với bạn',
  preference: 'Theo thể loại bạn quan tâm',
  popularity: 'Sách bán chạy và được đánh giá cao',
}

export function describeSource(source: RecommendationSource): string {
  return SOURCE_DESCRIPTIONS[source]
}
