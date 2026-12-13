import { useCallback } from 'react'
import { Link } from 'react-router'
import { getBooks, getCategories } from '../api/catalog'
import { BookGrid } from '../components/books/BookGrid'
import { buttonClasses } from '../components/ui/buttonClasses'
import { EmptyState } from '../components/ui/states'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../hooks/useAuth'

export const NEW_BOOKS_LIMIT = 10

// Trang chủ: lời chào, lối tắt thể loại, sách mới. B20 thêm các khối gợi ý.
export function HomePage() {
  const { status, user } = useAuth()
  const loadNewBooks = useCallback(() => getBooks({ ordering: '-created_at', page_size: NEW_BOOKS_LIMIT }), [])
  // Chờ biết đăng nhập hay chưa để request đầu tiên đã có token (giống các trang cá nhân hóa)
  const newBooks = useAsync(loadNewBooks, { enabled: status !== 'loading' })
  const categories = useAsync(getCategories)
  const categoryList = categories.data ?? []

  return (
    <div className="flex flex-col gap-8">
      <section className="rounded-card border border-border bg-primary-soft p-6 sm:p-8">
        <h1 className="text-xl font-semibold text-text sm:text-2xl">Nhà sách</h1>
        <p className="mt-2 text-text-muted">
          {user ? `Xin chào, ${user.full_name}.` : 'Chào mừng bạn đến với nhà sách trực tuyến.'}
        </p>
        <Link to="/books" className={buttonClasses('primary', 'md', 'mt-4')}>
          Khám phá sách
        </Link>
      </section>

      {categoryList.length > 0 && (
        <section aria-labelledby="home-categories" className="flex flex-col gap-3">
          <h2 id="home-categories" className="text-lg font-semibold text-text">
            Thể loại
          </h2>
          <ul className="flex gap-2 overflow-x-auto pb-1 sm:flex-wrap sm:overflow-visible">
            {categoryList.map((category) => (
              <li key={category.id} className="shrink-0">
                <Link
                  to={`/books?category=${encodeURIComponent(category.slug)}`}
                  className="inline-flex min-h-9 items-center rounded-full border border-border-strong bg-surface px-3 text-sm text-text hover:border-primary hover:text-primary"
                >
                  {category.name}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section aria-labelledby="home-new-books" className="flex flex-col gap-3">
        <div className="flex items-center justify-between gap-4">
          <h2 id="home-new-books" className="text-lg font-semibold text-text">
            Sách mới
          </h2>
          <Link to="/books" className="text-sm font-medium text-primary hover:text-primary-hover">
            Xem tất cả
          </Link>
        </div>
        <BookGrid
          books={newBooks.loading ? null : newBooks.data?.results}
          error={newBooks.error}
          onRetry={newBooks.reload}
          skeletonCount={NEW_BOOKS_LIMIT}
          empty={<EmptyState title="Chưa có sách" description="Nhà sách đang cập nhật sách mới, bạn quay lại sau nhé." />}
        />
      </section>
    </div>
  )
}
