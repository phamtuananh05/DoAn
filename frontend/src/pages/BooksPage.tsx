import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Navigate, useSearchParams } from 'react-router'
import { getBooks, getCategories, getPublishers } from '../api/catalog'
import { getApiError } from '../api/errors'
import { BookFilterPanel, type FilterPatch } from '../components/books/BookFilterPanel'
import { BookGrid } from '../components/books/BookGrid'
import { Button } from '../components/ui/Button'
import { Select } from '../components/ui/fields'
import { Modal } from '../components/ui/Modal'
import { Pagination } from '../components/ui/Pagination'
import { EmptyState } from '../components/ui/states'
import { useAsync } from '../hooks/useAsync'
import {
  BOOK_FILTER_KEYS,
  DEFAULT_ORDERING,
  hasActiveFilters,
  ORDERING_OPTIONS,
  readFilters,
  readPage,
  toListParams,
  type BookFilters,
} from '../lib/bookFilters'
import { searchPath } from '../lib/searchPath'
import type { AuthorBrief, BookSummary } from '../types/catalog'

// Kích thước trang mặc định của API (03-api.md mục 1.4)
const PAGE_SIZE = 20

const FILTER_KEY_SET = new Set<string>(BOOK_FILTER_KEYS)

// Tham số URL sai khiến API trả lỗi: 400 VALIDATION_ERROR theo tên tham số, hoặc 404 khi trang vượt quá
function invalidParams(error: unknown, page: number): string[] {
  const apiError = getApiError(error)
  if (!apiError) return []
  if (apiError.code === 'VALIDATION_ERROR') {
    return Object.keys(apiError.details).filter((key) => key === 'page' || FILTER_KEY_SET.has(key))
  }
  if (apiError.status === 404 && page > 1) return ['page']
  return []
}

function countActiveFilters(filters: BookFilters): number {
  const price = filters.min_price || filters.max_price ? 1 : 0
  return price + (['category', 'author', 'publisher', 'in_stock'] as const).filter((key) => filters[key]).length
}

// Tên tác giả trên chip: lấy từ lựa chọn trong phiên, sau đó từ sách trong kết quả
// (API không có GET /api/authors/{id})
function findAuthorName(id: string | undefined, picked: Record<string, string>, books: BookSummary[] | undefined) {
  if (!id) return ''
  if (picked[id]) return picked[id]
  const author = books?.flatMap((book) => book.authors).find((a) => String(a.id) === id)
  return author?.name ?? 'Tác giả đã chọn'
}

export function BooksPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const query = searchParams.toString()
  const filters = useMemo(() => readFilters(new URLSearchParams(query)), [query])
  const page = useMemo(() => readPage(new URLSearchParams(query)), [query])

  const loadBooks = useCallback(() => getBooks(toListParams(filters, page)), [filters, page])
  // Có từ khóa thì trang này chỉ chuyển sang /search (bên dưới), không gọi API
  const books = useAsync(loadBooks, { enabled: !filters.q })
  const categories = useAsync(getCategories)
  const publishers = useAsync(getPublishers)

  const [pickedAuthors, setPickedAuthors] = useState<Record<string, string>>({})
  const [filtersOpen, setFiltersOpen] = useState(false)
  const resultsRef = useRef<HTMLDivElement>(null)

  // Tham số sai trên URL (người dùng sửa tay, liên kết cũ): bỏ tham số đó rồi tải lại
  const invalid = useMemo(() => invalidParams(books.error, page), [books.error, page])
  useEffect(() => {
    if (invalid.length === 0) return
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev)
        for (const key of invalid) next.delete(key)
        return next
      },
      { replace: true },
    )
  }, [invalid, setSearchParams])

  // Đổi bộ lọc thì về trang 1
  const updateFilters = useCallback(
    (patch: FilterPatch) => {
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev)
        for (const [key, value] of Object.entries(patch)) {
          if (value) next.set(key, value)
          else next.delete(key)
        }
        next.delete('page')
        return next
      })
    },
    [setSearchParams],
  )

  function clearFilters() {
    updateFilters({
      category: null,
      author: null,
      publisher: null,
      min_price: null,
      max_price: null,
      in_stock: null,
    })
  }

  function goToPage(nextPage: number) {
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev)
      if (nextPage > 1) next.set('page', String(nextPage))
      else next.delete('page')
      return next
    })
    resultsRef.current?.scrollIntoView?.({ block: 'start' })
  }

  function pickAuthor(author: AuthorBrief) {
    setPickedAuthors((prev) => ({ ...prev, [String(author.id)]: author.name }))
  }

  // Liên kết cũ /books?q=: chuyển sang trang kết quả tìm kiếm, chỉ giữ thể loại
  // (/api/search chỉ nhận q, category, page)
  if (filters.q) return <Navigate replace to={searchPath(filters.q, filters.category)} />

  const categoryList = categories.data ?? []
  const category = filters.category ? categoryList.find((c) => c.slug === filters.category) : undefined
  const title = category?.name ?? 'Tất cả sách'
  const results = books.data?.results
  const activeCount = countActiveFilters(filters)
  const totalPages = books.data ? Math.max(1, Math.ceil(books.data.count / PAGE_SIZE)) : 1

  const panel = (
    <BookFilterPanel
      filters={filters}
      categories={categoryList}
      publishers={publishers.data ?? []}
      authorName={findAuthorName(filters.author, pickedAuthors, results)}
      onChange={updateFilters}
      onAuthorPicked={pickAuthor}
    />
  )

  const emptyAction = hasActiveFilters(filters) ? <Button onClick={clearFilters}>Xóa bộ lọc</Button> : null

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-xl font-semibold text-text sm:text-2xl">{title}</h1>
        {books.data && !books.loading && (
          <p className="mt-1 text-sm text-text-muted">{books.data.count} cuốn sách</p>
        )}
      </div>

      <div className="flex gap-8">
        <aside aria-label="Bộ lọc" className="hidden w-60 shrink-0 md:block">
          {panel}
        </aside>

        <div ref={resultsRef} className="flex min-w-0 flex-1 scroll-mt-32 flex-col gap-4">
          <div className="flex flex-wrap items-end gap-3">
            <Button
              variant="secondary"
              className="md:hidden"
              onClick={() => setFiltersOpen(true)}
              aria-haspopup="dialog"
            >
              {activeCount > 0 ? `Bộ lọc (${activeCount})` : 'Bộ lọc'}
            </Button>
            <div className="w-48">
              <Select
                label="Sắp xếp theo"
                value={filters.ordering ?? DEFAULT_ORDERING}
                onChange={(e) =>
                  updateFilters({ ordering: e.target.value === DEFAULT_ORDERING ? null : e.target.value })
                }
              >
                {ORDERING_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </Select>
            </div>
            {hasActiveFilters(filters) && (
              <Button variant="ghost" onClick={clearFilters} className="ml-auto">
                Xóa bộ lọc
              </Button>
            )}
          </div>

          <BookGrid
            books={books.loading || invalid.length > 0 ? null : results}
            error={invalid.length > 0 ? null : books.error}
            onRetry={books.reload}
            empty={
              <EmptyState
                title="Không tìm thấy sách phù hợp"
                description="Thử bỏ bớt bộ lọc hoặc tìm với từ khóa khác."
                action={emptyAction}
              />
            }
          />

          {books.data && !books.loading && (
            <Pagination page={page} totalPages={totalPages} onChange={goToPage} />
          )}
        </div>
      </div>

      {filtersOpen && (
        <Modal
          title="Bộ lọc"
          onClose={() => setFiltersOpen(false)}
          footer={
            <>
              {hasActiveFilters(filters) && (
                <Button variant="ghost" onClick={clearFilters}>
                  Xóa bộ lọc
                </Button>
              )}
              <Button onClick={() => setFiltersOpen(false)}>
                {books.data ? `Xem ${books.data.count} kết quả` : 'Xem kết quả'}
              </Button>
            </>
          }
        >
          {panel}
        </Modal>
      )}
    </div>
  )
}
