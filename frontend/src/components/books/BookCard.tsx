import { Link } from 'react-router'
import type { BookSummary } from '../../types/catalog'
import { Skeleton } from '../ui/states'
import { BookCover } from './BookCover'
import { Price } from './Price'
import { RatingStars } from './RatingStars'

// Thẻ sách trong danh sách; cả thẻ là liên kết tới trang chi tiết
export function BookCard({ book }: { book: BookSummary }) {
  const outOfStock = book.stock <= 0
  return (
    <Link
      to={`/books/${book.slug}`}
      className="group flex h-full flex-col gap-2 rounded-card border border-border bg-surface p-3 transition-shadow hover:shadow-md focus-visible:outline-2 focus-visible:outline-primary"
    >
      <div className="relative">
        <BookCover src={book.cover_image} title={book.title} />
        {outOfStock && (
          <span className="absolute top-2 left-2 rounded-control bg-text/80 px-2 py-0.5 text-xs font-medium text-surface">
            Hết hàng
          </span>
        )}
      </div>
      <h3 className="line-clamp-2 text-[15px] leading-snug font-medium text-text group-hover:text-primary">
        {book.title}
      </h3>
      {book.authors.length > 0 && (
        <p className="line-clamp-1 text-sm text-text-muted">{book.authors.map((a) => a.name).join(', ')}</p>
      )}
      <div className="mt-auto flex flex-col gap-1 pt-1">
        <RatingStars rating={book.avg_rating} count={book.rating_count} />
        <Price amount={book.price} />
      </div>
    </Link>
  )
}

// Khung giữ chỗ đúng hình thẻ sách khi đang tải
export function BookCardSkeleton() {
  return (
    <div aria-hidden="true" className="flex flex-col gap-2 rounded-card border border-border bg-surface p-3">
      <Skeleton className="aspect-[2/3] w-full" />
      <Skeleton className="h-4 w-full" />
      <Skeleton className="h-4 w-2/3" />
      <Skeleton className="h-3 w-1/2" />
      <Skeleton className="h-5 w-1/3" />
    </div>
  )
}
