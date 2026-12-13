import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { formatDateTime, formatPrice } from '../../lib/format'
import type { OrderDetail, OrderItem } from '../../types/order'
import { BookCover } from '../books/BookCover'

// Phần hiển thị chi tiết đơn dùng chung cho trang khách (UC14) và trang quản trị (UC22).
// Mọi thông tin lấy từ snapshot lúc đặt (02-database.md mục 2), không lấy dữ liệu hiện tại của sách.

// Đường dẫn của dòng sách; null thì hiện tên không có liên kết
export type OrderItemHref = (item: OrderItem) => string | null

// Thao tác thêm dưới mỗi dòng sách (ví dụ nút "Đánh giá" ở trang khách); null thì không có
export type OrderItemAction = (item: OrderItem) => ReactNode

function OrderItemRow({ item, href, action }: { item: OrderItem; href: string | null; action: ReactNode }) {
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
        {action && <div className="mt-1">{action}</div>}
      </div>
      <span className="shrink-0 font-medium text-text">{formatPrice(item.line_total)}</span>
    </li>
  )
}

export function InfoRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5 sm:flex-row sm:gap-4">
      <dt className="shrink-0 text-text-muted sm:w-36">{label}</dt>
      <dd className="min-w-0 whitespace-pre-line break-words text-text">{children}</dd>
    </div>
  )
}

// Khối có tiêu đề, khung thẻ
export function OrderSection({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="rounded-card border border-border bg-surface p-4">
      <h2 id={id} className="mb-3 font-semibold text-text">
        {title}
      </h2>
      {children}
    </section>
  )
}

/**
 * Bố cục chi tiết đơn: thông tin nhận hàng, sách đã đặt (cột chính), thanh toán (cột phụ).
 * `before` chèn vào đầu cột chính (ví dụ khối "Khách đặt" ở trang quản trị);
 * `actions` đặt dưới khối thanh toán (nút hủy, chuyển trạng thái);
 * `itemAction` thêm thao tác cho từng dòng sách (chỉ trang khách dùng).
 */
export function OrderDetailSections({
  order,
  itemHref,
  itemAction,
  before,
  actions,
}: {
  order: OrderDetail
  itemHref: OrderItemHref
  itemAction?: OrderItemAction
  before?: ReactNode
  actions?: ReactNode
}) {
  return (
    <div className="grid items-start gap-4 md:grid-cols-[1fr_320px] md:gap-6">
      <div className="flex flex-col gap-4">
        {before}
        <OrderSection id="recipient-heading" title="Thông tin nhận hàng">
          <dl className="flex flex-col gap-2 text-sm">
            <InfoRow label="Người nhận">{order.recipient_name}</InfoRow>
            <InfoRow label="Số điện thoại">{order.recipient_phone}</InfoRow>
            <InfoRow label="Địa chỉ">{order.shipping_address}</InfoRow>
            {order.note && <InfoRow label="Ghi chú">{order.note}</InfoRow>}
          </dl>
        </OrderSection>

        <section aria-labelledby="items-heading" className="rounded-card border border-border bg-surface px-4 pt-4">
          <h2 id="items-heading" className="font-semibold text-text">
            Sách đã đặt
          </h2>
          <ul className="divide-y divide-border">
            {order.items.map((item) => (
              <OrderItemRow key={item.book_id} item={item} href={itemHref(item)} action={itemAction?.(item) ?? null} />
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
        {actions}
      </aside>
    </div>
  )
}

// Các mốc thời gian dưới tiêu đề đơn
export function OrderTimestamps({ order }: { order: OrderDetail }) {
  return (
    <>
      <p className="text-sm text-text-muted">Đặt lúc {formatDateTime(order.created_at)}</p>
      {order.completed_at && (
        <p className="text-sm text-text-muted">Hoàn thành lúc {formatDateTime(order.completed_at)}</p>
      )}
      {order.cancelled_at && <p className="text-sm text-text-muted">Hủy lúc {formatDateTime(order.cancelled_at)}</p>}
    </>
  )
}
