import { useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { getApiError } from '../api/errors'
import { getCheckoutSummary, placeOrder } from '../api/orders'
import { AdminShoppingNotice } from '../components/AdminShoppingNotice'
import { BookCover } from '../components/books/BookCover'
import { CartIcon } from '../components/icons'
import { LoadingScreen } from '../components/LoadingScreen'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { buttonClasses } from '../components/ui/buttonClasses'
import { TextArea, TextField } from '../components/ui/fields'
import { EmptyState, ErrorState } from '../components/ui/states'
import { useToast } from '../components/ui/toastContext'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../hooks/useAuth'
import { useCart } from '../hooks/useCart'
import { errorMessage, fieldErrors } from '../lib/apiMessages'
import { lineProblem } from '../lib/cartLines'
import { formatPrice } from '../lib/format'
import type { CheckoutSummary } from '../types/order'

interface CheckoutValues {
  recipient_name: string
  recipient_phone: string
  shipping_address: string
  note: string
}

type CheckoutErrors = Partial<Record<keyof CheckoutValues, string>>

// Kiểm tra phía trình duyệt theo 03-api.md mục 1.7; server vẫn là nơi kiểm tra cuối cùng
function validateCheckout(values: CheckoutValues): CheckoutErrors {
  const errors: CheckoutErrors = {}
  const name = values.recipient_name.trim()
  if (!name) errors.recipient_name = 'Vui lòng nhập họ tên người nhận.'
  else if (name.length > 100) errors.recipient_name = 'Họ tên tối đa 100 ký tự.'

  const phone = values.recipient_phone.trim()
  if (!phone) errors.recipient_phone = 'Vui lòng nhập số điện thoại.'
  else if (!/^0\d{9}$/.test(phone)) errors.recipient_phone = 'Số điện thoại gồm 10 chữ số, bắt đầu bằng 0.'

  const address = values.shipping_address.trim()
  if (!address) errors.shipping_address = 'Vui lòng nhập địa chỉ nhận hàng.'
  else if (address.length > 255) errors.shipping_address = 'Địa chỉ tối đa 255 ký tự.'

  if (values.note.trim().length > 500) errors.note = 'Ghi chú tối đa 500 ký tự.'
  return errors
}

const FIELD_KEYS: (keyof CheckoutValues)[] = ['recipient_name', 'recipient_phone', 'shipping_address', 'note']

// Lỗi khiến giỏ hàng trên server khác với tóm tắt đang hiển thị: tải lại tóm tắt
const CART_CHANGED_CODES = new Set(['OUT_OF_STOCK', 'BOOK_UNAVAILABLE', 'CART_EMPTY'])

function SummaryRow({ label, value, strong = false }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className="flex items-center justify-between gap-4">
      <dt className={strong ? 'font-semibold text-text' : 'text-text-muted'}>{label}</dt>
      <dd className={strong ? 'text-lg font-bold text-price' : 'text-text'}>{value}</dd>
    </div>
  )
}

function CheckoutForm({ summary, onCartChanged }: { summary: CheckoutSummary; onCartChanged: () => void }) {
  const navigate = useNavigate()
  const { refreshCount } = useCart()
  const { showToast } = useToast()
  // Điền sẵn một lần từ hồ sơ; tải lại tóm tắt (sau lỗi tồn kho) không xóa thông tin khách đã sửa
  const [values, setValues] = useState<CheckoutValues>(() => ({
    recipient_name: summary.recipient_name,
    recipient_phone: summary.recipient_phone,
    shipping_address: summary.shipping_address,
    note: '',
  }))
  const [errors, setErrors] = useState<CheckoutErrors>({})
  const [formError, setFormError] = useState('')
  const [sending, setSending] = useState(false)
  // Chặn gửi chồng ngay lập tức (state chỉ đổi ở lần render sau)
  const sendingRef = useRef(false)
  // Đã đặt thành công: CART_EMPTY về sau (giỏ đã bị xóa) không phải lỗi của khách
  const placedRef = useRef(false)

  const problems = summary.items.filter((line) => lineProblem(line) !== null)

  function update(field: keyof CheckoutValues, value: string) {
    setValues((prev) => ({ ...prev, [field]: value }))
    setErrors((prev) => ({ ...prev, [field]: undefined }))
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (sendingRef.current || placedRef.current) return
    const clientErrors = validateCheckout(values)
    setErrors(clientErrors)
    setFormError('')
    if (Object.keys(clientErrors).length > 0) return

    sendingRef.current = true
    setSending(true)
    try {
      const order = await placeOrder({
        recipient_name: values.recipient_name.trim(),
        recipient_phone: values.recipient_phone.trim(),
        shipping_address: values.shipping_address.trim(),
        note: values.note.trim(),
      })
      placedRef.current = true
      refreshCount()
      showToast('Đặt hàng thành công')
      void navigate(`/orders/${encodeURIComponent(order.code)}`, { replace: true })
    } catch (err) {
      const apiError = getApiError(err)
      if (apiError?.code === 'CART_EMPTY' && placedRef.current) return
      if (apiError?.code === 'VALIDATION_ERROR') {
        const serverErrors = fieldErrors(err)
        const byField: CheckoutErrors = {}
        for (const key of FIELD_KEYS) if (serverErrors[key]) byField[key] = serverErrors[key]
        setErrors(byField)
        setFormError(serverErrors.non_field_errors ?? (Object.keys(byField).length ? '' : apiError.message))
      } else {
        setFormError(errorMessage(err))
        if (apiError && CART_CHANGED_CODES.has(apiError.code)) {
          onCartChanged()
          refreshCount()
        }
      }
    } finally {
      sendingRef.current = false
      setSending(false)
    }
  }

  return (
    <div className="grid items-start gap-6 md:grid-cols-[1fr_360px]">
      <form
        id="checkout-form"
        noValidate
        onSubmit={(e) => void handleSubmit(e)}
        className="flex flex-col gap-4 rounded-card border border-border bg-surface p-4 sm:p-5"
      >
        <h2 className="text-lg font-semibold text-text">Thông tin nhận hàng</h2>
        <TextField
          label="Họ tên người nhận"
          autoComplete="name"
          maxLength={100}
          value={values.recipient_name}
          error={errors.recipient_name}
          onChange={(e) => update('recipient_name', e.target.value)}
        />
        <TextField
          label="Số điện thoại"
          type="tel"
          inputMode="tel"
          autoComplete="tel"
          maxLength={10}
          value={values.recipient_phone}
          error={errors.recipient_phone}
          hint="10 chữ số, bắt đầu bằng 0."
          onChange={(e) => update('recipient_phone', e.target.value)}
        />
        <TextArea
          label="Địa chỉ nhận hàng"
          autoComplete="street-address"
          maxLength={255}
          rows={2}
          value={values.shipping_address}
          error={errors.shipping_address}
          onChange={(e) => update('shipping_address', e.target.value)}
        />
        <TextArea
          label="Ghi chú (không bắt buộc)"
          maxLength={500}
          rows={2}
          value={values.note}
          error={errors.note}
          hint={`${values.note.length}/500 ký tự`}
          onChange={(e) => update('note', e.target.value)}
        />
        <div className="rounded-control border border-border bg-surface-muted px-3 py-2.5 text-sm text-text">
          <p className="font-medium">Phương thức thanh toán</p>
          <p className="text-text-muted">Thanh toán khi nhận hàng (COD)</p>
        </div>
      </form>

      <aside
        aria-label="Đơn hàng của bạn"
        className="flex flex-col gap-4 rounded-card border border-border bg-surface p-4 sm:p-5 md:sticky md:top-24"
      >
        <h2 className="text-lg font-semibold text-text">Đơn hàng ({summary.items.length} sách)</h2>
        <ul className="flex flex-col gap-3">
          {summary.items.map((line) => {
            const problem = lineProblem(line)
            return (
              <li key={line.book.id} className="flex gap-3">
                <div className={`w-12 shrink-0 ${line.is_available ? '' : 'opacity-50'}`}>
                  <BookCover src={line.book.cover_image} title={line.book.title} />
                </div>
                <div className="flex min-w-0 flex-1 flex-col gap-0.5 text-sm">
                  <span className="line-clamp-2 font-medium text-text">{line.book.title}</span>
                  <span className="text-text-muted">
                    {line.quantity} × {formatPrice(line.book.price)}
                  </span>
                  {problem === 'UNAVAILABLE' && <span className="text-danger">Ngừng kinh doanh</span>}
                  {problem === 'OUT_OF_STOCK' && (
                    <span className="text-danger">
                      {line.stock <= 0 ? 'Đã hết hàng' : `Chỉ còn ${line.stock} cuốn`}
                    </span>
                  )}
                </div>
                {line.is_available && (
                  <span className="text-sm font-medium text-text">{formatPrice(line.line_total)}</span>
                )}
              </li>
            )
          })}
        </ul>

        <dl className="flex flex-col gap-2 border-t border-border pt-3 text-sm">
          <SummaryRow label="Tạm tính" value={formatPrice(summary.subtotal)} />
          <SummaryRow label="Phí vận chuyển" value={formatPrice(summary.shipping_fee)} />
          <SummaryRow label="Tổng cộng" value={formatPrice(summary.total_amount)} strong />
        </dl>

        {problems.length > 0 && (
          <Alert variant="warning">
            Giỏ hàng có sách ngừng kinh doanh hoặc không đủ hàng.{' '}
            <Link to="/cart" className="font-medium underline">
              Về giỏ hàng
            </Link>{' '}
            để sửa trước khi đặt.
          </Alert>
        )}
        {formError && <Alert>{formError}</Alert>}

        <Button
          type="submit"
          form="checkout-form"
          className="w-full"
          disabled={problems.length > 0}
          loading={sending}
          loadingText="Đang đặt hàng…"
        >
          Đặt hàng
        </Button>
      </aside>
    </div>
  )
}

function CheckoutView() {
  const summary = useAsync(getCheckoutSummary)

  let content
  if (!summary.data) {
    content = summary.error ? <ErrorState error={summary.error} onRetry={summary.reload} /> : <LoadingScreen />
  } else if (summary.data.items.length === 0) {
    content = (
      <EmptyState
        icon={<CartIcon width={24} height={24} />}
        title="Giỏ hàng trống"
        description="Không có sách nào để đặt hàng."
        action={
          <Link to="/cart" className={buttonClasses('primary')}>
            Về giỏ hàng
          </Link>
        }
      />
    )
  } else {
    content = <CheckoutForm summary={summary.data} onCartChanged={summary.reload} />
  }

  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-semibold text-text sm:text-2xl">Thanh toán</h1>
      {content}
    </div>
  )
}

// Trang thanh toán (UC13), nằm dưới RequireAuth
export function CheckoutPage() {
  const { user } = useAuth()
  if (user?.role === 'admin') return <AdminShoppingNotice title="Thanh toán" />
  return <CheckoutView />
}
