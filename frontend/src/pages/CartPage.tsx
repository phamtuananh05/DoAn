import { useCallback, useState, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router'
import { getCart, removeCartItem, updateCartItem } from '../api/cart'
import { getBooksByIds } from '../api/catalog'
import { getApiError } from '../api/errors'
import { addToCartErrorMessage } from '../cart/cartMessages'
import { AdminShoppingNotice } from '../components/AdminShoppingNotice'
import { CartLineRow } from '../components/cart/CartLineRow'
import { CartRecommendations } from '../components/cart/CartRecommendations'
import { CartIcon } from '../components/icons'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { buttonClasses } from '../components/ui/buttonClasses'
import { EmptyState, ErrorState, Skeleton } from '../components/ui/states'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../hooks/useAuth'
import { useCart } from '../hooks/useCart'
import { errorMessage } from '../lib/apiMessages'
import { lineProblem } from '../lib/cartLines'
import { formatPrice } from '../lib/format'
import { getGuestCart, pruneGuestCart, removeGuestCartItem, setGuestCartQuantity } from '../lib/guestStorage'
import { loginPathWithNext } from '../lib/redirect'
import type { CartLine } from '../types/cart'
import type { BookSummary } from '../types/catalog'

const CHECKOUT_PATH = '/checkout'

function CartSkeleton() {
  return (
    <div aria-busy="true" aria-label="Đang tải giỏ hàng" className="flex flex-col gap-4">
      {[0, 1, 2].map((i) => (
        <div key={i} className="flex gap-4">
          <Skeleton className="aspect-[2/3] w-16 sm:w-20" />
          <div className="flex flex-1 flex-col gap-2">
            <Skeleton className="h-5 w-2/3" />
            <Skeleton className="h-4 w-1/3" />
            <Skeleton className="h-10 w-32" />
          </div>
        </div>
      ))}
    </div>
  )
}

function PageTitle({ count }: { count?: number }) {
  return (
    <h1 className="text-xl font-semibold text-text sm:text-2xl">
      Giỏ hàng
      {count !== undefined && count > 0 && <span className="ml-2 text-base font-normal text-text-muted">({count} sách)</span>}
    </h1>
  )
}

// Phần hiển thị dùng chung cho giỏ khách vãng lai và giỏ khách hàng
function CartView({
  lines,
  subtotal,
  busyBookId,
  notice,
  error,
  canCheckout,
  blockedReason,
  onCheckout,
  onQuantityChange,
  onRemove,
}: {
  lines: CartLine[]
  subtotal: number
  busyBookId: number | null
  notice?: ReactNode
  error: string
  canCheckout: boolean
  blockedReason?: string
  onCheckout: () => void
  onQuantityChange: (line: CartLine, quantity: number) => void
  onRemove: (line: CartLine) => void
}) {
  if (lines.length === 0) {
    return (
      <div className="flex flex-col gap-4">
        <PageTitle />
        {notice}
        {error && <Alert>{error}</Alert>}
        <EmptyState
          icon={<CartIcon width={24} height={24} />}
          title="Giỏ hàng trống"
          description="Hãy chọn vài cuốn sách bạn thích rồi quay lại đây nhé."
          action={
            <Link to="/books" className={buttonClasses('primary')}>
              Xem sách
            </Link>
          }
        />
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-4">
      <PageTitle count={lines.length} />
      {notice}
      {error && <Alert>{error}</Alert>}
      <div className="grid items-start gap-6 md:grid-cols-[1fr_320px]">
        <ul className="divide-y divide-border rounded-card border border-border bg-surface px-4">
          {lines.map((line) => (
            <CartLineRow
              key={line.book.id}
              line={line}
              busy={busyBookId === line.book.id}
              onQuantityChange={(quantity) => onQuantityChange(line, quantity)}
              onRemove={() => onRemove(line)}
            />
          ))}
        </ul>

        <aside
          aria-label="Tóm tắt giỏ hàng"
          className="flex flex-col gap-3 rounded-card border border-border bg-surface p-4 md:sticky md:top-24"
        >
          <div className="flex items-center justify-between">
            <span className="text-text-muted">Tạm tính</span>
            <span className="text-lg font-bold text-price">{formatPrice(subtotal)}</span>
          </div>
          <p className="text-sm text-text-muted">Phí vận chuyển được tính ở bước thanh toán.</p>
          {blockedReason && <p className="text-sm text-danger">{blockedReason}</p>}
          <Button onClick={onCheckout} disabled={!canCheckout} className="w-full">
            Đặt hàng
          </Button>
        </aside>
      </div>
    </div>
  )
}

// ---------- Khách vãng lai: giỏ trong localStorage ----------

function guestLine(book: BookSummary, quantity: number): CartLine {
  return { book, quantity, line_total: book.price * quantity, is_available: true, stock: book.stock }
}

interface GuestCartData {
  lines: CartLine[]
  // Số sách bị bỏ vì không còn bán (không được GET /api/books?ids= trả về)
  removed: number
}

async function loadGuestCart(onPruned: () => void): Promise<GuestCartData> {
  const items = getGuestCart()
  const books = await getBooksByIds(items.map((item) => item.book_id))
  // Chỉ bỏ sách khi đã tải thành công; lỗi mạng thì giữ nguyên giỏ
  const kept = pruneGuestCart(books.map((book) => book.id))
  const byId = new Map(books.map((book) => [book.id, book]))
  // Giữ thứ tự trong localStorage (mới thêm đứng trước)
  const lines = kept.flatMap((item) => {
    const book = byId.get(item.book_id)
    return book ? [guestLine(book, item.quantity)] : []
  })
  const removed = items.length - kept.length
  if (removed > 0) onPruned()
  return { lines, removed }
}

function GuestCart() {
  const navigate = useNavigate()
  const { refreshCount } = useCart()
  // Đã bỏ sách khỏi localStorage thì cập nhật huy hiệu trên header
  const load = useCallback(() => loadGuestCart(refreshCount), [refreshCount])
  const cart = useAsync(load)
  const { setData } = cart
  const [error, setError] = useState('')
  const removed = cart.data?.removed ?? 0

  const replaceLines = useCallback(
    (update: (lines: CartLine[]) => CartLine[]) =>
      setData((prev) => (prev ? { ...prev, lines: update(prev.lines) } : prev)),
    [setData],
  )

  if (!cart.data) {
    return (
      <div className="flex flex-col gap-4">
        <PageTitle />
        {cart.error ? <ErrorState error={cart.error} onRetry={cart.reload} /> : <CartSkeleton />}
      </div>
    )
  }

  function handleQuantityChange(line: CartLine, quantity: number) {
    setError('')
    const result = setGuestCartQuantity(line.book.id, quantity, line.stock)
    if (result.ok) {
      replaceLines((lines) => lines.map((l) => (l.book.id === line.book.id ? guestLine(l.book, quantity) : l)))
      return
    }
    if (result.reason === 'NOT_IN_CART') {
      // Giỏ đã bị đổi ở tab khác: tải lại cho khớp
      cart.reload()
      refreshCount()
      return
    }
    if (result.reason === 'OUT_OF_STOCK') {
      setError(addToCartErrorMessage({ ok: false, reason: 'OUT_OF_STOCK', available: result.available, inCart: 0 }))
      return
    }
    const reason = result.reason === 'STORAGE_ERROR' ? 'STORAGE_ERROR' : 'INVALID_QUANTITY'
    setError(addToCartErrorMessage({ ok: false, reason }))
  }

  function handleRemove(line: CartLine) {
    setError('')
    const result = removeGuestCartItem(line.book.id)
    if (!result.ok) {
      setError(addToCartErrorMessage({ ok: false, reason: 'STORAGE_ERROR' }))
      return
    }
    replaceLines((lines) => lines.filter((l) => l.book.id !== line.book.id))
    refreshCount()
  }

  const { lines } = cart.data
  const subtotal = lines.reduce((sum, line) => sum + line.line_total, 0)
  // Sau khi đăng nhập, gộp giỏ tự cắt số lượng về tồn kho và bỏ sách hết hàng:
  // chỉ cần còn ít nhất một sách đang có hàng
  const canCheckout = lines.some((line) => line.stock > 0)

  return (
    <div className="flex flex-col gap-8">
      <CartView
        lines={lines}
        subtotal={subtotal}
        busyBookId={null}
        notice={
          removed > 0 && (
            <Alert variant="info">{removed} sách không còn bán đã được bỏ khỏi giỏ.</Alert>
          )
        }
        error={error}
        canCheckout={canCheckout}
        blockedReason={canCheckout ? undefined : 'Các sách trong giỏ đều đã hết hàng.'}
        // BR05: khách vãng lai phải đăng nhập trước khi đặt hàng
        onCheckout={() => void navigate(loginPathWithNext(CHECKOUT_PATH))}
        onQuantityChange={handleQuantityChange}
        onRemove={handleRemove}
      />
      {/* Gửi id các sách còn trong giỏ (đã bỏ sách không còn bán); thêm sách gợi ý thì đọc lại giỏ */}
      <CartRecommendations
        bookIds={lines.map((line) => line.book.id)}
        sendBookIds
        onAdded={cart.reload}
      />
    </div>
  )
}

// ---------- Khách hàng: giỏ trên server ----------

function CustomerCart() {
  const navigate = useNavigate()
  const { refreshCount } = useCart()
  const cart = useAsync(getCart)
  const { setData, reload } = cart
  const [busyBookId, setBusyBookId] = useState<number | null>(null)
  const [error, setError] = useState('')

  if (!cart.data) {
    return (
      <div className="flex flex-col gap-4">
        <PageTitle />
        {cart.error ? <ErrorState error={cart.error} onRetry={reload} /> : <CartSkeleton />}
      </div>
    )
  }

  // Lỗi nghiệp vụ (tồn kho đổi, sách bị ẩn, dòng đã bị xóa ở nơi khác): báo lỗi và tải lại giỏ
  function handleError(err: unknown) {
    const apiError = getApiError(err)
    if (apiError?.code === 'OUT_OF_STOCK') {
      const available = apiError.details.available
      setError(
        typeof available === 'number' && available > 0
          ? `Chỉ còn ${available} cuốn.`
          : 'Sách đã hết hàng.',
      )
    } else {
      setError(errorMessage(err))
    }
    if (apiError) {
      reload()
      refreshCount()
    }
  }

  async function handleQuantityChange(line: CartLine, quantity: number) {
    setError('')
    setBusyBookId(line.book.id)
    try {
      const updated = await updateCartItem(line.book.id, quantity)
      setData(() => updated)
    } catch (err) {
      handleError(err)
    } finally {
      setBusyBookId(null)
    }
  }

  async function handleRemove(line: CartLine) {
    setError('')
    setBusyBookId(line.book.id)
    try {
      await removeCartItem(line.book.id)
      setData((prev) =>
        prev
          ? {
              items: prev.items.filter((l) => l.book.id !== line.book.id),
              subtotal: prev.subtotal - (line.is_available ? line.line_total : 0),
            }
          : prev,
      )
      refreshCount()
    } catch (err) {
      handleError(err)
    } finally {
      setBusyBookId(null)
    }
  }

  const { items, subtotal } = cart.data
  // POST /api/orders từ chối cả giỏ nếu có một dòng lỗi: phải sửa hết trước khi đặt
  const hasProblem = items.some((line) => lineProblem(line) !== null)

  return (
    <div className="flex flex-col gap-8">
      <CartView
        lines={items}
        subtotal={subtotal}
        busyBookId={busyBookId}
        error={error}
        canCheckout={items.length > 0 && !hasProblem && busyBookId === null}
        blockedReason={
          hasProblem ? 'Xóa sách ngừng kinh doanh hoặc giảm số lượng trước khi đặt hàng.' : undefined
        }
        onCheckout={() => void navigate(CHECKOUT_PATH)}
        onQuantityChange={(line, quantity) => void handleQuantityChange(line, quantity)}
        onRemove={(line) => void handleRemove(line)}
      />
      {/* Server đọc giỏ của tài khoản; addCartItem đã xóa bộ nhớ đệm nhóm `user`, tải lại giỏ để khớp */}
      <CartRecommendations bookIds={items.map((line) => line.book.id)} sendBookIds={false} onAdded={reload} />
    </div>
  )
}

// Giỏ hàng công khai (BR03): khách vãng lai đọc localStorage, khách hàng dùng /api/cart
export function CartPage() {
  const { status, user } = useAuth()
  if (status === 'loading') {
    return (
      <div className="flex flex-col gap-4">
        <PageTitle />
        <CartSkeleton />
      </div>
    )
  }
  if (user?.role === 'admin') return <AdminShoppingNotice title="Giỏ hàng" />
  // Đổi người dùng thì dựng lại để tải đúng giỏ
  return status === 'authenticated' ? <CustomerCart key={user?.id} /> : <GuestCart />
}
