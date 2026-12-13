import { useCallback, useState, type ReactNode } from 'react'
import { Link, useParams } from 'react-router'
import { getApiError } from '../api/errors'
import { cancelOrder, getOrder } from '../api/orders'
import { AdminShoppingNotice } from '../components/AdminShoppingNotice'
import { BookCover } from '../components/books/BookCover'
import { LoadingScreen } from '../components/LoadingScreen'
import { OrderStatusBadge } from '../components/orders/OrderStatusBadge'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { buttonClasses } from '../components/ui/buttonClasses'
import { ConfirmDialog } from '../components/ui/ConfirmDialog'
import { EmptyState, ErrorState } from '../components/ui/states'
import { useToast } from '../components/ui/toastContext'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../hooks/useAuth'
import { errorMessage } from '../lib/apiMessages'
import { formatDateTime, formatPrice } from '../lib/format'
import type { OrderDetail, OrderItem } from '../types/order'

function BackLink() {
  return (
    <Link to="/orders" className="w-fit text-sm text-primary hover:text-primary-hover">
      ← Đơn hàng của tôi
    </Link>
  )
}

// Dòng sách hiển thị theo snapshot (tên, đơn giá lúc đặt); sách đã bị ẩn (book_slug = null) không có liên kết
function OrderItemRow({ item }: { item: OrderItem }) {
  const href = item.book_slug ? `/books/${item.book_slug}` : null
  return (
    <li className="flex gap-3 py-3">
      <div className="w-14 shrink-0">
        <BookCover src={item.cover_image} title={item.book_title} />
      </div>
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        {href ? (
          <Link to={href} className="line-clamp-2 font-medium text-text hover:text-primary">
            {item.book_title}
          </Link>
        ) : (
          <span className="line-clamp-2 font-medium text-text">{item.book_title}</span>
        )}
        <span className="text-sm text-text-muted">
          {item.quantity} × {formatPrice(item.unit_price)}
        </span>
      </div>
      <span className="shrink-0 font-medium text-text">{formatPrice(item.line_total)}</span>
    </li>
  )
}

function InfoRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5 sm:flex-row sm:gap-4">
      <dt className="shrink-0 text-text-muted sm:w-36">{label}</dt>
      <dd className="min-w-0 whitespace-pre-line break-words text-text">{children}</dd>
    </div>
  )
}

function OrderView({
  order,
  onCancelled,
  onStale,
}: {
  order: OrderDetail
  onCancelled: (order: OrderDetail) => void
  onStale: () => void
}) {
  const { showToast } = useToast()
  const [confirming, setConfirming] = useState(false)
  const [cancelling, setCancelling] = useState(false)
  const [error, setError] = useState('')

  async function handleCancel() {
    setCancelling(true)
    setError('')
    try {
      const updated = await cancelOrder(order.code)
      onCancelled(updated)
      showToast('Đã hủy đơn hàng')
    } catch (err) {
      setError(errorMessage(err))
      // Trạng thái đơn đã đổi (ví dụ quản trị viên vừa xác nhận): tải lại để hiện đúng
      if (getApiError(err)?.code === 'CANNOT_CANCEL') onStale()
    } finally {
      setCancelling(false)
      setConfirming(false)
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <BackLink />
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h1 className="text-xl font-semibold text-text sm:text-2xl">Đơn hàng {order.code}</h1>
          <p className="text-sm text-text-muted">Đặt lúc {formatDateTime(order.created_at)}</p>
          {order.completed_at && (
            <p className="text-sm text-text-muted">Hoàn thành lúc {formatDateTime(order.completed_at)}</p>
          )}
          {order.cancelled_at && (
            <p className="text-sm text-text-muted">Hủy lúc {formatDateTime(order.cancelled_at)}</p>
          )}
        </div>
        <OrderStatusBadge status={order.status} />
      </div>

      {error && <Alert>{error}</Alert>}

      <div className="grid items-start gap-4 md:grid-cols-[1fr_320px] md:gap-6">
        <div className="flex flex-col gap-4">
          <section aria-labelledby="recipient-heading" className="rounded-card border border-border bg-surface p-4">
            <h2 id="recipient-heading" className="mb-3 font-semibold text-text">
              Thông tin nhận hàng
            </h2>
            <dl className="flex flex-col gap-2 text-sm">
              <InfoRow label="Người nhận">{order.recipient_name}</InfoRow>
              <InfoRow label="Số điện thoại">{order.recipient_phone}</InfoRow>
              <InfoRow label="Địa chỉ">{order.shipping_address}</InfoRow>
              {order.note && <InfoRow label="Ghi chú">{order.note}</InfoRow>}
            </dl>
          </section>

          <section aria-labelledby="items-heading" className="rounded-card border border-border bg-surface px-4 pt-4">
            <h2 id="items-heading" className="font-semibold text-text">
              Sách đã đặt
            </h2>
            <ul className="divide-y divide-border">
              {order.items.map((item) => (
                <OrderItemRow key={item.book_id} item={item} />
              ))}
            </ul>
          </section>
        </div>

        <aside
          aria-label="Thanh toán"
          className="flex flex-col gap-3 rounded-card border border-border bg-surface p-4 text-sm"
        >
          <dl className="flex flex-col gap-2">
            <div className="flex justify-between gap-4">
              <dt className="text-text-muted">Tạm tính</dt>
              <dd className="text-text">{formatPrice(order.subtotal)}</dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-text-muted">Phí vận chuyển</dt>
              <dd className="text-text">{formatPrice(order.shipping_fee)}</dd>
            </div>
            <div className="flex items-center justify-between gap-4 border-t border-border pt-2">
              <dt className="font-semibold text-text">Tổng cộng</dt>
              <dd className="text-lg font-bold text-price">{formatPrice(order.total_amount)}</dd>
            </div>
          </dl>
          <p className="text-text-muted">Thanh toán khi nhận hàng (COD)</p>
          {order.status === 'pending' && (
            <Button variant="secondary" onClick={() => setConfirming(true)} className="w-full">
              Hủy đơn
            </Button>
          )}
        </aside>
      </div>

      {confirming && (
        <ConfirmDialog
          title="Hủy đơn hàng?"
          description={`Đơn ${order.code} sẽ bị hủy. Bạn không thể hoàn tác thao tác này.`}
          confirmLabel="Hủy đơn"
          cancelLabel="Không hủy"
          loading={cancelling}
          loadingText="Đang hủy…"
          onConfirm={() => void handleCancel()}
          onCancel={() => setConfirming(false)}
        />
      )}
    </div>
  )
}

function OrderDetailView({ code }: { code: string }) {
  const load = useCallback(() => getOrder(code), [code])
  const order = useAsync(load)
  const { setData } = order

  if (!order.data) {
    if (getApiError(order.error)?.status === 404) {
      return (
        <EmptyState
          title="Không tìm thấy đơn hàng"
          description="Đơn hàng không tồn tại hoặc không thuộc tài khoản của bạn."
          action={
            <Link to="/orders" className={buttonClasses('primary')}>
              Về danh sách đơn
            </Link>
          }
        />
      )
    }
    if (order.error) return <ErrorState error={order.error} onRetry={order.reload} />
    return <LoadingScreen />
  }

  return <OrderView order={order.data} onCancelled={(updated) => setData(() => updated)} onStale={order.reload} />
}

// Chi tiết đơn hàng (UC14), nằm dưới RequireAuth
export function OrderDetailPage() {
  const { code = '' } = useParams()
  const { user } = useAuth()
  if (user?.role === 'admin') return <AdminShoppingNotice title="Chi tiết đơn hàng" />
  return <OrderDetailView key={code} code={code} />
}
