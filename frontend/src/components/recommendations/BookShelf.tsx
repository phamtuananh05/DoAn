import { useRef, type ReactNode } from 'react'
import type { BookSummary } from '../../types/catalog'
import { BookCard, BookCardSkeleton } from '../books/BookCard'
import { ChevronLeftIcon, ChevronRightIcon } from '../icons'
import { ErrorState } from '../ui/states'

// Kệ sách cuộn ngang: điện thoại thấy khoảng 2 thẻ rưỡi (vuốt), màn hình lớn có nút cuộn
const LIST_CLASSES =
  '-mx-4 flex snap-x snap-mandatory gap-3 overflow-x-auto scroll-px-4 px-4 pb-2 sm:mx-0 sm:scroll-px-0 sm:gap-4 sm:px-0'
const ITEM_CLASSES = 'flex w-[42%] shrink-0 snap-start flex-col gap-2 sm:w-[30%] md:w-[23%] lg:w-[18.5%]'

function ScrollButton({ direction, onClick }: { direction: 'left' | 'right'; onClick: () => void }) {
  const Icon = direction === 'left' ? ChevronLeftIcon : ChevronRightIcon
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={direction === 'left' ? 'Xem sách trước' : 'Xem sách tiếp theo'}
      className="hidden h-9 w-9 items-center justify-center rounded-full border border-border-strong bg-surface text-text hover:border-primary hover:text-primary sm:flex"
    >
      <Icon />
    </button>
  )
}

/**
 * Một khối sách (gợi ý, kết quả phụ) có tiêu đề, mô tả và trạng thái tải/lỗi/rỗng.
 * `books` null hoặc undefined là đang tải. Rỗng thì hiện `empty`; không truyền `empty` thì ẩn cả khối.
 */
export function BookShelf({
  headingId,
  title,
  description,
  headerAction,
  books,
  error,
  onRetry,
  empty,
  skeletonCount = 5,
  renderAction,
}: {
  headingId: string
  title: string
  description?: string
  headerAction?: ReactNode
  books: BookSummary[] | null | undefined
  error?: unknown
  onRetry?: () => void
  empty?: ReactNode
  skeletonCount?: number
  // Nút đặt dưới từng thẻ (ngoài liên kết của thẻ), ví dụ "Thêm vào giỏ"
  renderAction?: (book: BookSummary) => ReactNode
}) {
  const listRef = useRef<HTMLUListElement>(null)
  if (!error && books && books.length === 0 && empty === undefined) return null

  function scroll(direction: 1 | -1) {
    const list = listRef.current
    list?.scrollBy?.({ left: direction * list.clientWidth * 0.9, behavior: 'smooth' })
  }

  let content: ReactNode
  if (error) {
    content = <ErrorState error={error} onRetry={onRetry} />
  } else if (!books) {
    content = (
      <div className={LIST_CLASSES} aria-busy="true" aria-label={`Đang tải ${title.toLowerCase()}`}>
        {Array.from({ length: skeletonCount }, (_, i) => (
          <div key={i} className={ITEM_CLASSES}>
            <BookCardSkeleton />
          </div>
        ))}
      </div>
    )
  } else if (books.length === 0) {
    content = empty
  } else {
    content = (
      <ul ref={listRef} className={LIST_CLASSES}>
        {books.map((book) => (
          <li key={book.id} className={ITEM_CLASSES}>
            <div className="flex-1">
              <BookCard book={book} />
            </div>
            {renderAction?.(book)}
          </li>
        ))}
      </ul>
    )
  }

  const scrollable = !error && books && books.length > 0
  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-3">
      <div className="flex items-end justify-between gap-4">
        <div className="min-w-0">
          <h2 id={headingId} className="text-lg font-semibold text-text">
            {title}
          </h2>
          {description && <p className="mt-0.5 text-sm text-text-muted">{description}</p>}
        </div>
        {(headerAction || scrollable) && (
          <div className="flex shrink-0 items-center gap-2">
            {headerAction}
            {scrollable && (
              <>
                <ScrollButton direction="left" onClick={() => scroll(-1)} />
                <ScrollButton direction="right" onClick={() => scroll(1)} />
              </>
            )}
          </div>
        )}
      </div>
      {content}
    </section>
  )
}
