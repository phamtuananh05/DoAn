import { useCallback, useState } from 'react'
import { Link, useParams } from 'react-router'
import { getAdminOrder, updateAdminOrderStatus } from '../api/admin/orders'
import { getApiError } from '../api/errors'
import { LoadingScreen } from '../components/LoadingScreen'
import { InfoRow, OrderDetailSections, OrderSection, OrderTimestamps } from '../components/orders/OrderDetailSections'
import { OrderStatusBadge } from '../components/orders/OrderStatusBadge'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { buttonClasses } from '../components/ui/buttonClasses'
import { ConfirmDialog } from '../components/ui/ConfirmDialog'
import { EmptyState, ErrorState } from '../components/ui/states'
import { useToast } from '../components/ui/toastContext'
import { useAsync } from '../hooks/useAsync'
import { errorMessage } from '../lib/apiMessages'
import { ORDER_STATUS_LABELS } from '../lib/format'
import type { AdminOrderDetail } from '../types/admin'
import type { OrderItem, OrderStatus } from '../types/order'
import { ADMIN_TRANSITIONS } from './orderTransitions'

function BackLink() {
  return (
    <Link to="/admin/orders" className="w-fit text-sm text-primary hover:text-primary-hover">
      ← Đơn hàng
    </Link>
  )
}

// Sách luôn còn trong hệ thống (chỉ ẩn, không xóa): liên kết tới trang sửa sách, kể cả sách đã ẩn
function adminItemHref(item: OrderItem): string {
  return `/admin/books/${item.book_id}`
}

function isOrderStatus(value: unknown): value is OrderStatus {
  return typeof value === 'string' && value in ORDER_STATUS_LABELS
}

function OrderView({
  order,
  onUpdated,
  onStale,
}: {
  order: AdminOrderDetail
  onUpdated: (order: AdminOrderDetail) => void
  onStale: () => void
}) {
  const { showToast } = useToast()
  const [pending, setPending] = useState<OrderStatus | null>(null)
  const [confirmingCancel, setConfirmingCancel] = useState(false)
  const [error, setError] = useState('')

  async function changeStatus(to: OrderStatus) {
    setPending(to)
    setError('')
    try {
      const updated = await updateAdminOrderStatus(order.code, to)
      onUpdated(updated)
      showToast(to === 'cancelled' ? 'Đã hủy đơn hàng' : `Đã chuyển đơn sang "${ORDER_STATUS_LABELS[to]}"`)
    } catch (err) {
      const apiError = getApiError(err)
      if (apiError?.code === 'INVALID_STATUS_TRANSITION') {
        // Đơn vừa bị đổi ở nơi khác (khách hủy, quản trị viên khác): báo trạng thái mới và tải lại
        const from = apiError.details.from
        setError(
          isOrderStatus(from)
            ? `Đơn vừa được chuyển sang "${ORDER_STATUS_LABELS[from]}". Thông tin đơn đã được tải lại.`
            : errorMessage(err),
        )
        onStale()
      } else {
        setError(errorMessage(err))
      }
    } finally {
      setPending(null)
      setConfirmingCancel(false)
    }
  }

  const transitions = ADMIN_TRANSITIONS[order.status]
  const actions =
    transitions.length > 0 ? (
      <div className="flex flex-col gap-2 border-t border-border pt-3">
        {transitions.map((transition) =>
          transition.to === 'cancelled' ? (
            <Button
              key={transition.to}
              variant="secondary"
              className="w-full"
              disabled={pending !== null}
              onClick={() => setConfirmingCancel(true)}
            >
              {transition.label}
            </Button>
          ) : (
            <Button
              key={transition.to}
              className="w-full"
              loading={pending === transition.to}
              disabled={pending !== null && pending !== transition.to}
              onClick={() => void changeStatus(transition.to)}
            >
              {transition.label}
            </Button>
          ),
        )}
      </div>
    ) : null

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
        itemHref={adminItemHref}
        before={
          <OrderSection id="customer-heading" title="Khách đặt">
            <dl className="flex flex-col gap-2 text-sm">
              <InfoRow label="Họ tên">{order.user.full_name || '—'}</InfoRow>
              <InfoRow label="Email">{order.user.email}</InfoRow>
            </dl>
          </OrderSection>
        }
        actions={actions}
      />

      {confirmingCancel && (
        <ConfirmDialog
          title="Hủy đơn hàng?"
          description={`Đơn ${order.code} sẽ bị hủy và tồn kho của các sách trong đơn được hoàn lại. Không thể hoàn tác thao tác này.`}
          confirmLabel="Hủy đơn"
          cancelLabel="Không hủy"
          loading={pending === 'cancelled'}
          loadingText="Đang hủy…"
          onConfirm={() => void changeStatus('cancelled')}
          onCancel={() => setConfirmingCancel(false)}
        />
      )}
    </div>
  )
}

function OrderDetailView({ code }: { code: string }) {
  const load = useCallback(() => getAdminOrder(code), [code])
  const order = useAsync(load)
  const { setData } = order

  if (!order.data) {
    if (getApiError(order.error)?.status === 404) {
      return (
        <EmptyState
          title="Không tìm thấy đơn hàng"
          description={`Không có đơn hàng mã ${code}.`}
          action={
            <Link to="/admin/orders" className={buttonClasses('primary')}>
              Về danh sách đơn
            </Link>
          }
        />
      )
    }
    if (order.error) return <ErrorState error={order.error} onRetry={order.reload} />
    return <LoadingScreen />
  }

  return <OrderView order={order.data} onUpdated={(updated) => setData(() => updated)} onStale={order.reload} />
}

// Chi tiết đơn và chuyển trạng thái (UC22)
export function AdminOrderDetailPage() {
  const { code = '' } = useParams()
  return <OrderDetailView key={code} code={code} />
}
