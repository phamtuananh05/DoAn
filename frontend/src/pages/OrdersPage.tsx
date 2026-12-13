import { useCallback } from 'react'
import { Link, useSearchParams } from 'react-router'
import { getOrders } from '../api/orders'
import { AdminShoppingNotice } from '../components/AdminShoppingNotice'
import { BookCover } from '../components/books/BookCover'
import { OrderStatusBadge } from '../components/orders/OrderStatusBadge'
import { buttonClasses } from '../components/ui/buttonClasses'
import { Pagination } from '../components/ui/Pagination'
import { EmptyState, ErrorState, Skeleton } from '../components/ui/states'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../hooks/useAuth'
import { readPage } from '../lib/bookFilters'
import { formatDateTime, formatPrice, ORDER_STATUS_LABELS } from '../lib/format'
import type { OrderListItem, OrderStatus } from '../types/order'

// Kích thước trang mặc định của API (03-api.md mục 1.4)
const PAGE_SIZE = 20
// Số sách hiện trước trong mỗi đơn; còn lại ghi "và N sách khác"
const PREVIEW_ITEMS = 3

const STATUSES = Object.keys(ORDER_STATUS_LABELS) as OrderStatus[]

function readStatus(value: string | null): OrderStatus | undefined {
  return STATUSES.find((status) => status === value)
}

function OrderCard({ order }: { order: OrderListItem }) {
  const href = `/orders/${encodeURIComponent(order.code)}`
  const preview = order.items.slice(0, PREVIEW_ITEMS)
  const more = order.items.length - preview.length
  return (
    <li className="flex flex-col gap-3 rounded-card border border-border bg-surface p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-col">
          <Link to={href} className="font-semibold text-text hover:text-primary">
            Đơn {order.code}
          </Link>
          <span className="text-sm text-text-muted">Đặt lúc {formatDateTime(order.created_at)}</span>
        </div>
        <OrderStatusBadge status={order.status} />
      </div>

      <ul className="flex flex-col gap-2 border-y border-border py-3">
        {preview.map((item) => (
          <li key={item.book_id} className="flex items-center gap-3 text-sm">
            <div className="w-10 shrink-0">
              <BookCover src={item.cover_image} title={item.book_title} />
            </div>
            <span className="line-clamp-2 min-w-0 flex-1 text-text">{item.book_title}</span>
            <span className="shrink-0 text-text-muted">× {item.quantity}</span>
          </li>
        ))}
        {more > 0 && <li className="text-sm text-text-muted">và {more} sách khác</li>}
      </ul>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm text-text-muted">
          {order.total_quantity} cuốn · Tổng tiền{' '}
          <span className="font-bold text-price">{formatPrice(order.total_amount)}</span>
        </span>
        <Link to={href} className={buttonClasses('secondary', 'sm')} aria-label={`Xem chi tiết đơn ${order.code}`}>
          Xem chi tiết
        </Link>
      </div>
    </li>
  )
}

function OrdersSkeleton() {
  return (
    <div aria-busy="true" aria-label="Đang tải đơn hàng" className="flex flex-col gap-4">
      {[0, 1, 2].map((i) => (
        <Skeleton key={i} className="h-40 w-full" />
      ))}
    </div>
  )
}

function OrdersView() {
  const [searchParams, setSearchParams] = useSearchParams()
  const status = readStatus(searchParams.get('status'))
  const page = readPage(searchParams)
  const load = useCallback(() => getOrders({ status, page: page > 1 ? page : undefined }), [status, page])
  const orders = useAsync(load)

  // Đổi trạng thái thì về trang 1
  function tabTarget(value: OrderStatus | undefined) {
    return { search: value ? `?status=${value}` : '' }
  }

  function goToPage(next: number) {
    setSearchParams((prev) => {
      const params = new URLSearchParams(prev)
      if (next > 1) params.set('page', String(next))
      else params.delete('page')
      return params
    })
    window.scrollTo({ top: 0 })
  }

  let content
  if (!orders.data) {
    content = orders.error ? <ErrorState error={orders.error} onRetry={orders.reload} /> : <OrdersSkeleton />
  } else if (orders.data.results.length === 0) {
    content = status ? (
      <EmptyState title={`Không có đơn hàng nào ở trạng thái "${ORDER_STATUS_LABELS[status]}"`} />
    ) : (
      <EmptyState
        title="Bạn chưa có đơn hàng nào"
        description="Đơn hàng bạn đặt sẽ hiển thị ở đây."
        action={
          <Link to="/books" className={buttonClasses('primary')}>
            Xem sách
          </Link>
        }
      />
    )
  } else {
    const totalPages = Math.max(1, Math.ceil(orders.data.count / PAGE_SIZE))
    content = (
      <>
        <ul aria-busy={orders.loading || undefined} className="flex flex-col gap-4">
          {orders.data.results.map((order) => (
            <OrderCard key={order.code} order={order} />
          ))}
        </ul>
        <Pagination page={page} totalPages={totalPages} onChange={goToPage} />
      </>
    )
  }

  const tabs: { value: OrderStatus | undefined; label: string }[] = [
    { value: undefined, label: 'Tất cả' },
    ...STATUSES.map((value) => ({ value, label: ORDER_STATUS_LABELS[value] })),
  ]

  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-semibold text-text sm:text-2xl">Đơn hàng của tôi</h1>
      {/* Trên điện thoại các tab cuộn ngang */}
      <nav aria-label="Lọc theo trạng thái" className="-mx-4 overflow-x-auto px-4">
        <ul className="flex w-max gap-2">
          {tabs.map((tab) => {
            const active = tab.value === status
            return (
              <li key={tab.label}>
                <Link
                  to={tabTarget(tab.value)}
                  aria-current={active ? 'page' : undefined}
                  className={`inline-flex min-h-10 items-center rounded-full border px-4 text-sm font-medium whitespace-nowrap ${
                    active
                      ? 'border-primary bg-primary text-on-primary'
                      : 'border-border-strong bg-surface text-text hover:bg-surface-muted'
                  }`}
                >
                  {tab.label}
                </Link>
              </li>
            )
          })}
        </ul>
      </nav>
      {content}
    </div>
  )
}

// Lịch sử đơn hàng (UC14), nằm dưới RequireAuth
export function OrdersPage() {
  const { user } = useAuth()
  if (user?.role === 'admin') return <AdminShoppingNotice title="Đơn hàng của tôi" />
  return <OrdersView />
}
