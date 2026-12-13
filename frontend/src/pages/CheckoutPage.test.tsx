import { fireEvent, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getMe, refreshSession } from '../api/auth'
import { getCart } from '../api/cart'
import { getCheckoutSummary, getOrder, placeOrder } from '../api/orders'
import { resetBootstrapSession } from '../auth/bootstrap'
import { setGuestPreferences } from '../lib/guestStorage'
import { apiError, makeCartLine, makeOrder, makeUser, renderApp } from '../test/utils'
import type { CheckoutSummary, OrderDetail } from '../types/order'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/orders')

function makeSummary(overrides: Partial<CheckoutSummary> = {}): CheckoutSummary {
  return {
    items: [makeCartLine({}, { quantity: 2 })],
    subtotal: 172000,
    shipping_fee: 30000,
    total_amount: 202000,
    recipient_name: 'Nguyễn An',
    recipient_phone: '0912345678',
    shipping_address: '12 Trần Phú, Hà Đông, Hà Nội',
    ...overrides,
  }
}

beforeEach(() => {
  resetBootstrapSession()
  setGuestPreferences({ category_ids: [], answered: true })
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser('customer'))
  vi.mocked(getCart).mockResolvedValue({ items: [makeCartLine()], subtotal: 86000 })
  vi.mocked(getCheckoutSummary).mockResolvedValue(makeSummary())
  vi.mocked(getOrder).mockResolvedValue(makeOrder())
})

async function openCheckout() {
  const result = renderApp('/checkout')
  await screen.findByLabelText('Họ tên người nhận')
  return result
}

describe('trang thanh toán', () => {
  it('khách vãng lai bị chuyển tới đăng nhập kèm next=/checkout', async () => {
    vi.mocked(refreshSession).mockRejectedValue(new Error('401'))
    const { router } = renderApp('/checkout')

    await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
    expect(router.state.location.search).toBe('?next=%2Fcheckout')
    expect(getCheckoutSummary).not.toHaveBeenCalled()
  })

  it('điền sẵn thông tin nhận hàng và hiện tổng tiền từ tóm tắt', async () => {
    await openCheckout()

    expect(screen.getByLabelText('Họ tên người nhận')).toHaveValue('Nguyễn An')
    expect(screen.getByLabelText('Số điện thoại')).toHaveValue('0912345678')
    expect(screen.getByLabelText('Địa chỉ nhận hàng')).toHaveValue('12 Trần Phú, Hà Đông, Hà Nội')
    expect(screen.getByText('30.000đ')).toBeInTheDocument()
    expect(screen.getByText('202.000đ')).toBeInTheDocument()
    expect(screen.getAllByText('Thanh toán khi nhận hàng (COD)').length).toBeGreaterThan(0)
  })

  it('số điện thoại sai thì báo lỗi ở trường, không gửi request', async () => {
    const user = userEvent.setup()
    await openCheckout()
    const phone = screen.getByLabelText('Số điện thoại')

    await user.clear(phone)
    await user.type(phone, '12345')
    await user.click(screen.getByRole('button', { name: 'Đặt hàng' }))

    expect(await screen.findByText('Số điện thoại gồm 10 chữ số, bắt đầu bằng 0.')).toBeInTheDocument()
    expect(phone).toHaveAttribute('aria-invalid', 'true')
    expect(placeOrder).not.toHaveBeenCalled()
  })

  it('đặt thành công: gửi thông tin đã cắt khoảng trắng, chuyển tới chi tiết đơn, cập nhật huy hiệu giỏ', async () => {
    const user = userEvent.setup()
    vi.mocked(placeOrder).mockResolvedValue(makeOrder())
    const { router } = await openCheckout()
    expect(await screen.findByRole('link', { name: 'Giỏ hàng (1 sách)' })).toBeInTheDocument()

    vi.mocked(getCart).mockResolvedValue({ items: [], subtotal: 0 })
    await user.type(screen.getByLabelText('Ghi chú (không bắt buộc)'), '  Giao giờ hành chính  ')
    await user.click(screen.getByRole('button', { name: 'Đặt hàng' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/orders/DH20270115000123'))
    expect(placeOrder).toHaveBeenCalledWith({
      recipient_name: 'Nguyễn An',
      recipient_phone: '0912345678',
      shipping_address: '12 Trần Phú, Hà Đông, Hà Nội',
      note: 'Giao giờ hành chính',
    })
    expect(await screen.findByText('Đặt hàng thành công')).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: 'Giỏ hàng' })).toBeInTheDocument()
  })

  it('bấm "Đặt hàng" hai lần liên tiếp chỉ gửi một request', async () => {
    let finish: (order: OrderDetail) => void = () => {}
    vi.mocked(placeOrder).mockReturnValue(new Promise((resolve) => (finish = resolve)))
    const { router } = await openCheckout()

    // Gửi form hai lần ngay lập tức, trước khi nút kịp bị tắt
    const checkoutForm = document.getElementById('checkout-form') as HTMLFormElement
    fireEvent.submit(checkoutForm)
    fireEvent.submit(checkoutForm)
    expect(placeOrder).toHaveBeenCalledTimes(1)
    expect(await screen.findByRole('button', { name: 'Đang đặt hàng…' })).toBeDisabled()

    finish(makeOrder())
    await waitFor(() => expect(router.state.location.pathname).toBe('/orders/DH20270115000123'))
    expect(placeOrder).toHaveBeenCalledTimes(1)
  })

  it('quay lại trang thanh toán sau khi đặt thành công (giỏ đã trống): không hiện lỗi', async () => {
    vi.mocked(getCheckoutSummary).mockResolvedValue(makeSummary({ items: [], subtotal: 0, total_amount: 30000 }))
    renderApp('/checkout')

    expect(await screen.findByRole('heading', { name: 'Giỏ hàng trống' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Về giỏ hàng' })).toHaveAttribute('href', '/cart')
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('OUT_OF_STOCK khi đặt: hiện thông báo và tải lại tóm tắt', async () => {
    const user = userEvent.setup()
    vi.mocked(placeOrder).mockRejectedValue(
      apiError(400, 'OUT_OF_STOCK', 'Sách "Đắc Nhân Tâm" chỉ còn 1 cuốn.', { book_id: 5, available: 1 }),
    )
    await openCheckout()
    vi.mocked(getCheckoutSummary).mockResolvedValue(
      makeSummary({ items: [makeCartLine({ stock: 1 }, { quantity: 2, stock: 1 })] }),
    )

    await user.click(screen.getByRole('button', { name: 'Đặt hàng' }))

    expect(await screen.findByText('Sách "Đắc Nhân Tâm" chỉ còn 1 cuốn.')).toBeInTheDocument()
    expect(await screen.findByText('Chỉ còn 1 cuốn')).toBeInTheDocument()
    expect(getCheckoutSummary).toHaveBeenCalledTimes(2)
    expect(screen.getByRole('button', { name: 'Đặt hàng' })).toBeDisabled()
    expect(screen.getByRole('link', { name: 'Về giỏ hàng' })).toHaveAttribute('href', '/cart')
  })

  it('lỗi từng trường từ server hiện dưới đúng ô', async () => {
    const user = userEvent.setup()
    vi.mocked(placeOrder).mockRejectedValue(
      apiError(400, 'VALIDATION_ERROR', 'Dữ liệu không hợp lệ', {
        shipping_address: ['Địa chỉ không hợp lệ.'],
      }),
    )
    await openCheckout()

    await user.click(screen.getByRole('button', { name: 'Đặt hàng' }))

    expect(await screen.findByText('Địa chỉ không hợp lệ.')).toBeInTheDocument()
    expect(screen.getByLabelText('Địa chỉ nhận hàng')).toHaveAttribute('aria-invalid', 'true')
  })

  it('tài khoản quản trị: hiện thông báo, không gọi API', async () => {
    vi.mocked(getMe).mockResolvedValue(makeUser('admin'))
    renderApp('/checkout')

    expect(await screen.findByText('Tài khoản quản trị không dùng chức năng mua hàng.')).toBeInTheDocument()
    expect(getCheckoutSummary).not.toHaveBeenCalled()
  })
})
