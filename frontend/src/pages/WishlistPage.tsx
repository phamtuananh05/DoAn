import { useCallback, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { getWishlist, removeFromWishlist } from '../api/wishlist'
import { AdminShoppingNotice } from '../components/AdminShoppingNotice'
import { BookGrid } from '../components/books/BookGrid'
import { HeartIcon } from '../components/icons'
import { Button } from '../components/ui/Button'
import { buttonClasses } from '../components/ui/buttonClasses'
import { Pagination } from '../components/ui/Pagination'
import { EmptyState } from '../components/ui/states'
import { useToast } from '../components/ui/toastContext'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../hooks/useAuth'
import { errorMessage } from '../lib/apiMessages'
import { readPage } from '../lib/bookFilters'
import type { BookSummary } from '../types/catalog'

// Kích thước trang mặc định của API (03-api.md mục 1.4)
const PAGE_SIZE = 20

function WishlistView() {
  const [searchParams, setSearchParams] = useSearchParams()
  const page = readPage(searchParams)
  const load = useCallback(() => getWishlist(page > 1 ? page : undefined), [page])
  const wishlist = useAsync(load)
  const { setData, reload } = wishlist
  const { showToast } = useToast()
  const [busyBookId, setBusyBookId] = useState<number | null>(null)

  function goToPage(next: number) {
    setSearchParams((prev) => {
      const params = new URLSearchParams(prev)
      if (next > 1) params.set('page', String(next))
      else params.delete('page')
      return params
    })
    window.scrollTo({ top: 0 })
  }

  async function handleRemove(book: BookSummary) {
    setBusyBookId(book.id)
    try {
      await removeFromWishlist(book.id)
    } catch (err) {
      showToast(errorMessage(err), 'error')
      return
    } finally {
      setBusyBookId(null)
    }
    showToast('Đã bỏ khỏi yêu thích')
    const current = wishlist.data
    const remaining = current ? current.results.filter((b) => b.id !== book.id) : []
    const count = Math.max(0, (current?.count ?? 1) - 1)
    if (remaining.length === 0 && count > 0) {
      // Trang hiện tại đã hết sách nhưng còn sách ở trang khác
      if (page > 1) goToPage(page - 1)
      else reload()
      return
    }
    setData((prev) => (prev ? { ...prev, count, results: prev.results.filter((b) => b.id !== book.id) } : prev))
  }

  const totalPages = wishlist.data ? Math.max(1, Math.ceil(wishlist.data.count / PAGE_SIZE)) : 1

  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-semibold text-text sm:text-2xl">
        Sách yêu thích
        {wishlist.data && wishlist.data.count > 0 && (
          <span className="ml-2 text-base font-normal text-text-muted">({wishlist.data.count} sách)</span>
        )}
      </h1>
      <BookGrid
        books={wishlist.data ? wishlist.data.results : null}
        error={wishlist.data ? null : wishlist.error}
        onRetry={reload}
        empty={
          <EmptyState
            icon={<HeartIcon width={24} height={24} />}
            title="Chưa có sách yêu thích"
            description="Bấm “Yêu thích” ở trang sách để lưu lại những cuốn bạn muốn đọc."
            action={
              <Link to="/books" className={buttonClasses('primary')}>
                Xem sách
              </Link>
            }
          />
        }
        renderAction={(book) => (
          <Button
            variant="secondary"
            size="sm"
            className="w-full"
            disabled={busyBookId === book.id}
            onClick={() => void handleRemove(book)}
            aria-label={`Bỏ yêu thích ${book.title}`}
          >
            <HeartIcon filled width={16} height={16} className="text-price" />
            Bỏ yêu thích
          </Button>
        )}
      />
      <Pagination page={page} totalPages={totalPages} onChange={goToPage} />
    </div>
  )
}

// Sách yêu thích (UC12), nằm dưới RequireAuth
export function WishlistPage() {
  const { user } = useAuth()
  if (user?.role === 'admin') return <AdminShoppingNotice title="Sách yêu thích" />
  return <WishlistView />
}
