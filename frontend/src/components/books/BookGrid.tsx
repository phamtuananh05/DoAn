import type { ReactNode } from 'react'
import type { BookSummary } from '../../types/catalog'
import { ErrorState } from '../ui/states'
import { BookCard, BookCardSkeleton } from './BookCard'

const GRID_CLASSES = 'grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 md:grid-cols-4 lg:grid-cols-5'

// Lưới sách kèm trạng thái: đang tải (khung giữ chỗ), lỗi (nút thử lại), rỗng (nội dung `empty`)
export function BookGrid({
  books,
  error,
  onRetry,
  empty,
  skeletonCount = 10,
}: {
  books: BookSummary[] | null | undefined
  error?: unknown
  onRetry?: () => void
  empty: ReactNode
  skeletonCount?: number
}) {
  if (error) return <ErrorState error={error} onRetry={onRetry} />
  if (!books) {
    return (
      <div className={GRID_CLASSES} aria-busy="true" aria-label="Đang tải sách">
        {Array.from({ length: skeletonCount }, (_, i) => (
          <BookCardSkeleton key={i} />
        ))}
      </div>
    )
  }
  if (books.length === 0) return <>{empty}</>
  return (
    <ul className={GRID_CLASSES}>
      {books.map((book) => (
        <li key={book.id}>
          <BookCard book={book} />
        </li>
      ))}
    </ul>
  )
}
