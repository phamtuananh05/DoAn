import type { ReactNode } from 'react'
import { useRecommendations } from '../../hooks/useRecommendations'
import { describeSource } from '../../lib/recommendationSource'
import type { RecommendationGroup } from '../../recommendations/cache'
import type { BookSummary } from '../../types/catalog'
import type { RecommendationList, RecommendationSource } from '../../types/recommendation'
import { Alert } from '../ui/Alert'
import { ErrorBoundary } from '../ui/ErrorBoundary'
import { BookShelf } from './BookShelf'

export interface RecommendationSectionProps {
  headingId: string
  // Tiêu đề cố định, hoặc theo `source` thực tế (null khi đang tải)
  title: string | ((source: RecommendationSource | null) => string)
  // Khóa bộ nhớ đệm, gồm đủ tham số của request (xem useRecommendations)
  cacheKey: string
  group: RecommendationGroup
  // Bọc bằng useCallback theo tham số
  load: () => Promise<RecommendationList>
  enabled?: boolean
  // Hiện câu mô tả theo `source` dưới tiêu đề (mặc định có)
  showSource?: boolean
  // Ẩn cả khối theo kết quả, ví dụ "Người đọc sách này cũng thích" khi không dùng được CF.
  // Có hideWhen thì không hiện khung giữ chỗ lúc đang tải.
  hideWhen?: (list: RecommendationList) => boolean
  headerAction?: ReactNode
  renderAction?: (book: BookSummary) => ReactNode
  skeletonCount?: number
}

function SectionContent({
  headingId,
  title,
  cacheKey,
  group,
  load,
  enabled,
  showSource = true,
  hideWhen,
  headerAction,
  renderAction,
  skeletonCount,
}: RecommendationSectionProps) {
  const list = useRecommendations(cacheKey, group, load, { enabled })
  const data = list.data
  if (hideWhen && !list.error) {
    // Khối có thể bị ẩn: không hiện khung giữ chỗ để tránh hiện rồi biến mất
    if (!data || hideWhen(data)) return null
  }

  const source = data?.source ?? null
  return (
    <BookShelf
      headingId={headingId}
      title={typeof title === 'function' ? title(source) : title}
      description={showSource && source ? describeSource(source) : undefined}
      headerAction={headerAction}
      books={list.loading && !data ? null : data?.results}
      error={list.error}
      onRetry={list.reload}
      skeletonCount={skeletonCount}
      renderAction={renderAction}
    />
  )
}

/**
 * Khối gợi ý tự tải dữ liệu (qua bộ nhớ đệm phía client), có trạng thái tải/lỗi/rỗng.
 * Lỗi API hiện trong khối kèm nút "Thử lại"; lỗi hiển thị bị chặn trong khối (ErrorBoundary),
 * nên một khối gợi ý hỏng không làm hỏng trang. Danh sách rỗng thì ẩn khối.
 */
export function RecommendationSection(props: RecommendationSectionProps) {
  const fallbackTitle = typeof props.title === 'function' ? props.title(null) : props.title
  return (
    <ErrorBoundary
      resetKey={props.cacheKey}
      fallback={
        <section aria-label={fallbackTitle}>
          <Alert variant="warning">Không hiển thị được mục “{fallbackTitle}”. Bạn thử tải lại trang nhé.</Alert>
        </section>
      }
    >
      <SectionContent {...props} />
    </ErrorBoundary>
  )
}
