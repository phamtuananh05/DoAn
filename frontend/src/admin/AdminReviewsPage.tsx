import { useCallback, useState } from 'react'
import { Link } from 'react-router'
import { getAdminBook } from '../api/admin/books'
import { getAdminReviews, setAdminReviewVisible } from '../api/admin/reviews'
import { AdminPageHeader } from '../components/admin/AdminPageHeader'
import { DataTable, type Column } from '../components/admin/DataTable'
import { FilterBar } from '../components/admin/FilterBar'
import { RatingStars } from '../components/books/RatingStars'
import { CloseIcon } from '../components/icons'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { Select } from '../components/ui/fields'
import { Pagination } from '../components/ui/Pagination'
import { EmptyState } from '../components/ui/states'
import { useToast } from '../components/ui/toastContext'
import { useAsync } from '../hooks/useAsync'
import { useListParams } from '../hooks/useListParams'
import { errorMessage } from '../lib/apiMessages'
import { formatDateTime } from '../lib/format'
import type { AdminReview } from '../types/admin'

// Kích thước trang mặc định của API (03-api.md mục 1.4)
const PAGE_SIZE = 20
const FILTER_KEYS = ['is_visible', 'book'] as const
// Bình luận dài hơn thì rút gọn, bấm "Xem thêm" để đọc hết
const COMMENT_PREVIEW_LENGTH = 200

// Bình luận là văn bản thường (React tự thoát HTML), giữ xuống dòng
function ReviewComment({ comment }: { comment: string }) {
  const [expanded, setExpanded] = useState(false)
  if (!comment) return <span className="text-text-muted">—</span>
  const long = comment.length > COMMENT_PREVIEW_LENGTH
  const text = long && !expanded ? `${comment.slice(0, COMMENT_PREVIEW_LENGTH).trimEnd()}…` : comment
  return (
    <div className="flex min-w-56 max-w-md flex-col items-start gap-1">
      <p className="whitespace-pre-line break-words">{text}</p>
      {long && (
        <button
          type="button"
          onClick={() => setExpanded((value) => !value)}
          aria-expanded={expanded}
          className="text-sm text-primary hover:text-primary-hover"
        >
          {expanded ? 'Thu gọn' : 'Xem thêm'}
        </button>
      )}
    </div>
  )
}

// Chip "Sách: <tên>" của bộ lọc ?book=; tên lấy từ chi tiết sách quản trị, lỗi thì hiện mã sách
function BookFilterChip({ bookId, onClear }: { bookId: number; onClear: () => void }) {
  const load = useCallback(() => getAdminBook(bookId), [bookId])
  const book = useAsync(load)
  const name = book.data?.title ?? `#${bookId}`
  return (
    <span className="inline-flex w-fit max-w-full items-center gap-1 rounded-full bg-primary-soft py-1 pr-1 pl-3 text-sm text-primary">
      <span className="truncate">Sách: {name}</span>
      <button
        type="button"
        onClick={onClear}
        aria-label="Bỏ lọc theo sách"
        className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full hover:bg-surface"
      >
        <CloseIcon width={14} height={14} />
      </button>
    </span>
  )
}

// Quản lý đánh giá (UC24): lọc hiện/ẩn, theo sách; ẩn/hiện (đảo được)
export function AdminReviewsPage() {
  const { showToast } = useToast()
  const { page, filters, hasFilters, setFilters, clearFilters, setPage } = useListParams(FILTER_KEYS)
  const { is_visible: isVisible, book } = filters
  // Mã sách trên URL phải là số nguyên dương; sai thì không gọi API
  const bookValid = book === '' || /^[1-9]\d*$/.test(book)
  const load = useCallback(
    () => getAdminReviews({ is_visible: isVisible, book, page: page > 1 ? page : undefined }),
    [isVisible, book, page],
  )
  const list = useAsync(load, { enabled: bookValid })
  const { setData } = list
  const [togglingId, setTogglingId] = useState<number | null>(null)

  async function toggleVisible(review: AdminReview) {
    setTogglingId(review.id)
    try {
      const updated = await setAdminReviewVisible(review.id, !review.is_visible)
      setData((prev) => prev && { ...prev, results: prev.results.map((row) => (row.id === review.id ? updated : row)) })
      showToast(updated.is_visible ? 'Đã hiện đánh giá' : 'Đã ẩn đánh giá')
    } catch (err) {
      showToast(errorMessage(err), 'error')
    } finally {
      setTogglingId(null)
    }
  }

  const columns: Column<AdminReview>[] = [
    {
      key: 'book',
      header: 'Sách',
      cell: (row) => (
        <Link to={`/admin/books/${row.book.id}`} className="block min-w-40 font-medium text-text hover:text-primary">
          {row.book.title}
        </Link>
      ),
    },
    {
      key: 'user',
      header: 'Người viết',
      cell: (row) => (
        <div className="flex min-w-36 flex-col">
          <span>{row.user.full_name || row.user.email}</span>
          {row.user.full_name && <span className="break-all text-text-muted">{row.user.email}</span>}
        </div>
      ),
    },
    { key: 'rating', header: 'Số sao', cell: (row) => <RatingStars rating={row.rating} /> },
    { key: 'comment', header: 'Bình luận', cell: (row) => <ReviewComment comment={row.comment} /> },
    {
      key: 'created',
      header: 'Ngày viết',
      className: 'whitespace-nowrap',
      cell: (row) => formatDateTime(row.created_at),
    },
    {
      key: 'status',
      header: 'Trạng thái',
      cell: (row) =>
        row.is_visible ? (
          <span className="inline-flex rounded-full bg-success-soft px-2.5 py-0.5 text-xs font-medium whitespace-nowrap text-success">
            Đang hiện
          </span>
        ) : (
          <span className="inline-flex rounded-full bg-surface-muted px-2.5 py-0.5 text-xs font-medium whitespace-nowrap text-text-muted">
            Đã ẩn
          </span>
        ),
    },
    {
      key: 'actions',
      header: <span className="sr-only">Thao tác</span>,
      className: 'text-right',
      cell: (row) => (
        <Button
          variant={row.is_visible ? 'ghost' : 'secondary'}
          size="sm"
          loading={togglingId === row.id}
          disabled={togglingId !== null && togglingId !== row.id}
          onClick={() => void toggleVisible(row)}
          aria-label={`${row.is_visible ? 'Ẩn' : 'Hiện'} đánh giá của ${row.user.email} cho ${row.book.title}`}
        >
          {row.is_visible ? 'Ẩn' : 'Hiện'}
        </Button>
      ),
    },
  ]

  const empty = hasFilters ? (
    <EmptyState
      title="Không có kết quả phù hợp"
      description="Không có đánh giá nào khớp với bộ lọc hiện tại."
      action={
        <Button variant="secondary" onClick={clearFilters}>
          Xóa bộ lọc
        </Button>
      }
    />
  ) : (
    <EmptyState title="Chưa có đánh giá nào" />
  )

  const totalPages = list.data ? Math.max(1, Math.ceil(list.data.count / PAGE_SIZE)) : 1

  return (
    <div className="flex flex-col gap-4">
      <AdminPageHeader
        title="Đánh giá"
        description={list.data && bookValid ? `${list.data.count} đánh giá` : undefined}
      />
      <FilterBar hasFilters={hasFilters} onClear={clearFilters}>
        <div className="sm:w-44">
          <Select
            label="Trạng thái"
            value={isVisible}
            onChange={(event) => setFilters({ is_visible: event.target.value })}
          >
            <option value="">Tất cả</option>
            <option value="true">Đang hiện</option>
            <option value="false">Đã ẩn</option>
          </Select>
        </div>
      </FilterBar>
      {book !== '' && bookValid && (
        <BookFilterChip key={book} bookId={Number(book)} onClear={() => setFilters({ book: '' })} />
      )}
      {bookValid ? (
        <>
          <DataTable
            caption="Danh sách đánh giá"
            columns={columns}
            rows={list.data?.results ?? null}
            rowKey={(row) => row.id}
            loading={list.loading}
            error={list.error}
            onRetry={list.reload}
            empty={empty}
          />
          <Pagination page={page} totalPages={totalPages} onChange={setPage} />
        </>
      ) : (
        <Alert>
          <div className="flex flex-wrap items-center gap-3">
            <span>Mã sách trong bộ lọc không hợp lệ.</span>
            <Button variant="secondary" size="sm" onClick={() => setFilters({ book: '' })}>
              Bỏ lọc theo sách
            </Button>
          </div>
        </Alert>
      )}
    </div>
  )
}
