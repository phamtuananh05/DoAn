import { useCallback, useEffect, useMemo, useRef } from 'react'
import { Link, Navigate, useSearchParams } from 'react-router'
import { getCategories } from '../api/catalog'
import { getApiError } from '../api/errors'
import { searchBooks } from '../api/search'
import { BookGrid } from '../components/books/BookGrid'
import { BookShelf } from '../components/recommendations/BookShelf'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { buttonClasses } from '../components/ui/buttonClasses'
import { Select } from '../components/ui/fields'
import { Pagination } from '../components/ui/Pagination'
import { EmptyState } from '../components/ui/states'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../hooks/useAuth'
import { forgetEmptySearchSuggestions } from '../hooks/useSearchSuggestions'
import { readPage } from '../lib/bookFilters'
import { describeSource } from '../lib/recommendationSource'
import { normalizeKeyword, searchPath } from '../lib/searchPath'
import type { SearchFallback } from '../types/search'

// Kích thước trang mặc định của API (03-api.md mục 1.4)
const PAGE_SIZE = 20

// Tiêu đề khối dự phòng khi không có kết quả (04-goi-y.md mục 8, trạng thái 4)
const FALLBACK_TITLES: Record<SearchFallback['source'], string> = {
  cb: 'Sách có nội dung gần với từ khóa',
  popularity: 'Sách bán chạy',
}

/**
 * Trang kết quả tìm kiếm /search?q=&category=&page= (04-goi-y.md mục 8):
 * - trạng thái 3 (có kết quả): lưới sách, phân trang, khối "Có thể bạn cũng thích";
 * - trạng thái 4 (không có kết quả): thông báo rỗng và khối dự phòng (`fallback`).
 * "Có phải bạn muốn tìm" hiện ở cả hai trạng thái khi server trả `did_you_mean`.
 */
export function SearchPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const { status, user } = useAuth()
  const query = searchParams.toString()
  const { q, category, page } = useMemo(() => {
    const params = new URLSearchParams(query)
    return {
      q: normalizeKeyword(params.get('q') ?? ''),
      category: params.get('category')?.trim() || undefined,
      page: readPage(params),
    }
  }, [query])
  const isCustomer = status === 'authenticated' && user?.role === 'customer'

  const loadResults = useCallback(async () => {
    const data = await searchBooks({ q, category, page })
    // Server vừa ghi search_logs (trang 1): "Tìm kiếm gần đây" của khách hàng đã đổi
    if (isCustomer && page === 1) forgetEmptySearchSuggestions()
    return data
  }, [q, category, page, isCustomer])
  // Chờ khôi phục phiên để request đầu có token: khách hàng được xếp theo Hybrid, log đúng người dùng
  const search = useAsync(loadResults, { enabled: status !== 'loading' && q !== '' })
  const categories = useAsync(getCategories)
  const resultsRef = useRef<HTMLDivElement>(null)

  // Trang vượt quá (liên kết cũ, sửa tay URL): bỏ `page` rồi tải lại
  const pageOverflow = getApiError(search.error)?.status === 404 && page > 1
  useEffect(() => {
    if (!pageOverflow) return
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev)
        next.delete('page')
        return next
      },
      { replace: true },
    )
  }, [pageOverflow, setSearchParams])

  const changeCategory = useCallback(
    (slug: string) => {
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev)
        if (slug) next.set('category', slug)
        else next.delete('category')
        next.delete('page')
        return next
      })
    },
    [setSearchParams],
  )

  function goToPage(nextPage: number) {
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev)
      if (nextPage > 1) next.set('page', String(nextPage))
      else next.delete('page')
      return next
    })
    resultsRef.current?.scrollIntoView?.({ block: 'start' })
  }

  if (!q) {
    return <Navigate replace to={category ? `/books?category=${encodeURIComponent(category)}` : '/books'} />
  }

  const data = search.loading ? null : search.data
  const results = data?.results
  const hasResults = Boolean(results && results.length > 0)
  const totalPages = data ? Math.max(1, Math.ceil(data.count / PAGE_SIZE)) : 1

  const emptyAction = category ? (
    <Button onClick={() => changeCategory('')}>Tìm trong tất cả thể loại</Button>
  ) : (
    <Link to="/books" className={buttonClasses('primary')}>
      Xem tất cả sách
    </Link>
  )

  return (
    <div className="flex flex-col gap-8">
      <div ref={resultsRef} className="flex scroll-mt-32 flex-col gap-4">
        <div>
          <h1 className="text-xl font-semibold break-words text-text sm:text-2xl">Kết quả tìm kiếm cho “{q}”</h1>
          {data && <p className="mt-1 text-sm text-text-muted">{data.count} cuốn sách</p>}
        </div>

        <div className="w-full sm:w-60">
          <Select label="Thể loại" value={category ?? ''} onChange={(e) => changeCategory(e.target.value)}>
            <option value="">Tất cả thể loại</option>
            {(categories.data ?? []).map((item) => (
              <option key={item.id} value={item.slug}>
                {item.name}
              </option>
            ))}
          </Select>
        </div>

        {data?.did_you_mean && (
          <Alert variant="info">
            Có phải bạn muốn tìm:{' '}
            <Link to={searchPath(data.did_you_mean, category)} className="font-semibold underline">
              {data.did_you_mean}
            </Link>
          </Alert>
        )}

        <BookGrid
          books={pageOverflow ? null : results}
          error={pageOverflow ? null : search.error}
          onRetry={search.reload}
          empty={
            <EmptyState
              title="Không tìm thấy sách phù hợp"
              description="Hãy thử từ khóa khác, ngắn hơn hoặc kiểm tra lại chính tả."
              action={emptyAction}
            />
          }
        />

        {hasResults && <Pagination page={page} totalPages={totalPages} onChange={goToPage} />}
      </div>

      {data && hasResults && (
        <BookShelf
          headingId="search-recommendations"
          title="Có thể bạn cũng thích"
          description={data.recommendations_source ? describeSource(data.recommendations_source) : undefined}
          books={data.recommendations}
        />
      )}

      {data && !hasResults && data.fallback && (
        <BookShelf
          headingId="search-fallback"
          title={FALLBACK_TITLES[data.fallback.source]}
          books={data.fallback.results}
        />
      )}
    </div>
  )
}
