import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getMe, refreshSession } from '../api/auth'
import { getCart } from '../api/cart'
import { cancelOrder, getOrder, getOrders } from '../api/orders'
import { resetBootstrapSession } from '../auth/bootstrap'
import { setGuestPreferences } from '../lib/guestStorage'
import { apiError, makeOrder, makeOrderItem, makeUser, paginated, renderApp } from '../test/utils'
import type { OrderListItem, OrderStatus } from '../types/order'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/orders')

const CODE = 'DH20270115000123'
const XSS = '<img src=x onerror=alert(1)>'

function listItem(overrides: Partial<OrderListItem> = {}): OrderListItem {
  return {
    code: CODE,
    status: 'pending',
    created_at: '2027-01-15T07:30:00Z',
    total_amount: 202000,
    total_quantity: 2,
    items: [makeOrderItem()],
    ...overrides,
  }
}

beforeEach(() => {
  resetBootstrapSession()
  setGuestPreferences({ category_ids: [], answered: true })
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser('customer'))
  vi.mocked(getCart).mockResolvedValue({ items: [], subtotal: 0 })
})

describe('lịch sử đơn hàng', () => {
  it('hiện đơn hàng, lọc theo trạng thái gửi tham số status', async () => {
    const user = userEvent.setup()
    vi.mocked(getOrders).mockResolvedValue(paginated([listItem()]))
    const { router } = renderApp('/orders')

    const card = (await screen.findByRole('link', { name: `Đơn ${CODE}` })).closest('li')
    expect(card).not.toBeNull()
    expect(within(card as HTMLElement).getByText('Chờ xác nhận')).toBeInTheDocument()
    expect(within(card as HTMLElement).getByText('202.000đ')).toBeInTheDocument()
    expect(getOrders).toHaveBeenLastCalledWith({ status: undefined, page: undefined })

    await user.click(screen.getByRole('link', { name: 'Đã hủy' }))
    expect(router.state.location.search).toBe('?status=cancelled')
    expect(getOrders).toHaveBeenLastCalledWith({ status: 'cancelled', page: undefined })
  })

  it('trạng thái lạ trên URL bị bỏ qua', async () => {
    vi.mocked(getOrders).mockResolvedValue(paginated([listItem()]))
    renderApp('/orders?status=abc&page=2')

    await screen.findByRole('link', { name: `Đơn ${CODE}` })
    expect(getOrders).toHaveBeenCalledWith({ status: undefined, page: 2 })
  })

  it('chưa có đơn: hiện trạng thái rỗng và nút xem sách', async () => {
    vi.mocked(getOrders).mockResolvedValue(paginated([]))
    renderApp('/orders')

    expect(await screen.findByRole('heading', { name: 'Bạn chưa có đơn hàng nào' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Xem sách' })).toHaveAttribute('href', '/books')
  })

  it('menu tài khoản có liên kết Đơn hàng của tôi', async () => {
    const user = userEvent.setup()
    vi.mocked(getOrders).mockResolvedValue(paginated([]))
    renderApp('/orders')

    await user.click(await screen.findByRole('button', { name: 'Tài khoản Nguyễn An' }))
    expect(screen.getByRole('menuitem', { name: 'Đơn hàng của tôi' })).toHaveAttribute('href', '/orders')
  })
})

describe('chi tiết đơn hàng', () => {
  it('hiện thông tin snapshot; sách đã bị ẩn (book_slug = null) không có liên kết', async () => {
    vi.mocked(getOrder).mockResolvedValue(
      makeOrder({
        items: [
          makeOrderItem(),
          makeOrderItem({ book_id: 9, book_title: 'Sách Đã Ẩn', book_slug: null, quantity: 1, line_total: 50000 }),
        ],
      }),
    )
    renderApp(`/orders/${CODE}`)

    expect(await screen.findByRole('heading', { level: 1, name: `Đơn hàng ${CODE}` })).toBeInTheDocument()
    expect(getOrder).toHaveBeenCalledWith(CODE)
    expect(screen.getByRole('link', { name: 'Đắc Nhân Tâm' })).toHaveAttribute('href', '/books/dac-nhan-tam')
    // Tên sách xuất hiện ở dòng sách và ở khung ảnh bìa thay thế: không chỗ nào là liên kết
    for (const node of screen.getAllByText('Sách Đã Ẩn')) expect(node.closest('a')).toBeNull()
    expect(screen.queryByRole('link', { name: 'Sách Đã Ẩn' })).not.toBeInTheDocument()
    expect(screen.getByText('12 Trần Phú, Hà Đông, Hà Nội')).toBeInTheDocument()
    expect(screen.getByText('Đặt lúc 15/01/2027 14:30')).toBeInTheDocument()
  })

  it('ghi chú và địa chỉ chứa HTML hiển thị nguyên văn', async () => {
    vi.mocked(getOrder).mockResolvedValue(makeOrder({ note: XSS, shipping_address: `Số 1 ${XSS}` }))
    renderApp(`/orders/${CODE}`)

    expect(await screen.findByText(XSS)).toBeInTheDocument()
    expect(screen.getByText(`Số 1 ${XSS}`)).toBeInTheDocument()
    expect(document.querySelector('img')).toBeNull()
  })

  it('hủy đơn pending qua hộp xác nhận', async () => {
    const user = userEvent.setup()
    vi.mocked(getOrder).mockResolvedValue(makeOrder())
    vi.mocked(cancelOrder).mockResolvedValue(
      makeOrder({ status: 'cancelled', cancelled_at: '2027-01-15T08:00:00Z' }),
    )
    renderApp(`/orders/${CODE}`)

    await user.click(await screen.findByRole('button', { name: 'Hủy đơn' }))
    const dialog = screen.getByRole('dialog', { name: 'Hủy đơn hàng?' })
    expect(cancelOrder).not.toHaveBeenCalled()

    await user.click(within(dialog).getByRole('button', { name: 'Hủy đơn' }))

    expect(cancelOrder).toHaveBeenCalledWith(CODE)
    expect(await screen.findByText('Đã hủy đơn hàng')).toBeInTheDocument()
    expect(screen.getByText('Đã hủy')).toBeInTheDocument()
    expect(screen.getByText('Hủy lúc 15/01/2027 15:00')).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Hủy đơn' })).not.toBeInTheDocument()
  })

  it('bấm "Không hủy" thì đóng hộp, không gọi API', async () => {
    const user = userEvent.setup()
    vi.mocked(getOrder).mockResolvedValue(makeOrder())
    renderApp(`/orders/${CODE}`)

    await user.click(await screen.findByRole('button', { name: 'Hủy đơn' }))
    await user.click(screen.getByRole('button', { name: 'Không hủy' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(cancelOrder).not.toHaveBeenCalled()
  })

  it('CANNOT_CANCEL: hiện thông báo của server và tải lại đơn', async () => {
    const user = userEvent.setup()
    vi.mocked(getOrder).mockResolvedValueOnce(makeOrder())
    vi.mocked(getOrder).mockResolvedValue(makeOrder({ status: 'confirmed' }))
    vi.mocked(cancelOrder).mockRejectedValue(
      apiError(400, 'CANNOT_CANCEL', 'Chỉ hủy được đơn đang chờ xác nhận.', { status: 'confirmed' }),
    )
    renderApp(`/orders/${CODE}`)

    await user.click(await screen.findByRole('button', { name: 'Hủy đơn' }))
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Hủy đơn' }))

    expect(await screen.findByText('Chỉ hủy được đơn đang chờ xác nhận.')).toBeInTheDocument()
    expect(await screen.findByText('Đã xác nhận')).toBeInTheDocument()
    expect(getOrder).toHaveBeenCalledTimes(2)
    expect(screen.queryByRole('button', { name: 'Hủy đơn' })).not.toBeInTheDocument()
  })

  it('đơn đã xác nhận không có nút hủy', async () => {
    vi.mocked(getOrder).mockResolvedValue(makeOrder({ status: 'confirmed' }))
    renderApp(`/orders/${CODE}`)

    expect(await screen.findByText('Đã xác nhận')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Hủy đơn' })).not.toBeInTheDocument()
  })

  it('đơn hoàn thành: mỗi sách còn bán có nút "Đánh giá" tới khối đánh giá; sách đã ẩn không có', async () => {
    vi.mocked(getOrder).mockResolvedValue(
      makeOrder({
        status: 'completed',
        completed_at: '2027-01-18T03:00:00Z',
        items: [
          makeOrderItem(),
          makeOrderItem({ book_id: 9, book_title: 'Sách Đã Ẩn', book_slug: null, quantity: 1, line_total: 50000 }),
        ],
      }),
    )
    renderApp(`/orders/${CODE}`)

    const reviewLink = await screen.findByRole('link', { name: 'Đánh giá Đắc Nhân Tâm' })
    expect(reviewLink).toHaveAttribute('href', '/books/dac-nhan-tam#danh-gia')
    expect(reviewLink).toHaveTextContent('Đánh giá')
    expect(screen.queryByRole('link', { name: 'Đánh giá Sách Đã Ẩn' })).not.toBeInTheDocument()
    expect(screen.getAllByRole('link', { name: /^Đánh giá/ })).toHaveLength(1)
  })

  it.each<OrderStatus>(['pending', 'confirmed', 'shipping', 'cancelled'])(
    'đơn %s không có nút "Đánh giá"',
    async (status) => {
      vi.mocked(getOrder).mockResolvedValue(makeOrder({ status }))
      renderApp(`/orders/${CODE}`)

      expect(await screen.findByRole('link', { name: 'Đắc Nhân Tâm' })).toBeInTheDocument()
      expect(screen.queryByRole('link', { name: /^Đánh giá/ })).not.toBeInTheDocument()
    },
  )

  it('mã đơn không tồn tại hoặc của người khác (404): "Không tìm thấy đơn hàng"', async () => {
    vi.mocked(getOrder).mockRejectedValue(apiError(404, 'NOT_FOUND'))
    renderApp('/orders/DH000')

    expect(await screen.findByRole('heading', { name: 'Không tìm thấy đơn hàng' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Về danh sách đơn' })).toHaveAttribute('href', '/orders')
  })
})
