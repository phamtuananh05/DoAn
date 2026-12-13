import { useCallback, useState } from 'react'
import { Link, useParams } from 'react-router'
import { getApiError } from '../api/errors'
import { cancelOrder, getOrder } from '../api/orders'
import { AdminShoppingNotice } from '../components/AdminShoppingNotice'
import { LoadingScreen } from '../components/LoadingScreen'
import { OrderDetailSections, OrderTimestamps } from '../components/orders/OrderDetailSections'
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
import type { OrderDetail, OrderItem } from '../types/order'

function BackLink() {
  return (
    <Link to="/orders" className="w-fit text-sm text-primary hover:text-primary-hover">
      ← Đơn hàng của tôi
    </Link>
  )
}

// Sách đã bị ẩn (book_slug = null) không có liên kết
function customerItemHref(item: OrderItem): string | null {
  return item.book_slug ? `/books/${item.book_slug}` : null
}

// Đơn đã hoàn thành: nút "Đánh giá" dẫn tới khối đánh giá của sách (UC15); sách đã ẩn thì không có
function reviewAction(item: OrderItem) {
  if (!item.book_slug) return null
  return (
    <Link
      to={`/books/${item.book_slug}#danh-gia`}
      aria-label={`Đánh giá ${item.book_title}`}
      className={buttonClasses('secondary', 'sm')}
    >
      Đánh giá
    </Link>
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
          <OrderTimestamps order={order} />
        </div>
        <OrderStatusBadge status={order.status} />
      </div>

      {error && <Alert>{error}</Alert>}

      <OrderDetailSections
        order={order}
        itemHref={customerItemHref}
        itemAction={order.status === 'completed' ? reviewAction : undefined}
        actions={
          order.status === 'pending' && (
            <Button variant="secondary" onClick={() => setConfirming(true)} className="w-full">
              Hủy đơn
            </Button>
          )
        }
      />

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
