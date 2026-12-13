import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getAdminOrder, updateAdminOrderStatus } from '../api/admin/orders'
import { getMe, refreshSession } from '../api/auth'
import { resetBootstrapSession } from '../auth/bootstrap'
import { apiError, makeOrder, makeOrderItem, makeUser, renderApp } from '../test/utils'
import type { AdminOrderDetail } from '../types/admin'
import type { OrderStatus } from '../types/order'
// Nạp sẵn trang tải riêng (React.lazy): lần biên dịch đầu có thể lâu hơn thời gian chờ của findBy
import './AdminOrderDetailPage'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/admin/orders')

const CODE = 'DH20270115000123'

function makeAdminOrder(overrides: Partial<AdminOrderDetail> = {}): AdminOrderDetail {
  return {
    ...makeOrder(),
    user: { id: 2, email: 'customer@example.com', full_name: 'Nguyễn An' },
    ...overrides,
  }
}

beforeEach(() => {
  resetBootstrapSession()
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser('admin'))
})

const ACTION_NAMES = ['Xác nhận đơn', 'Giao hàng', 'Hoàn thành', 'Hủy đơn']

describe('chi tiết đơn quản trị', () => {
  it.each<[OrderStatus, string[]]>([
    ['pending', ['Xác nhận đơn', 'Hủy đơn']],
    ['confirmed', ['Giao hàng', 'Hủy đơn']],
    ['shipping', ['Hoàn thành']],
    ['completed', []],
    ['cancelled', []],
  ])('đơn %s chỉ có đúng các nút hợp lệ', async (status, expected) => {
    vi.mocked(getAdminOrder).mockResolvedValue(makeAdminOrder({ status }))
    renderApp(`/admin/orders/${CODE}`)

    await screen.findByRole('heading', { level: 1, name: `Đơn hàng ${CODE}` })
    const payment = screen.getByRole('complementary', { name: 'Thanh toán' })
    const shown = within(payment)
      .queryAllByRole('button')
      .map((button) => button.textContent)
    expect(shown).toEqual(expected)
    for (const name of ACTION_NAMES.filter((n) => !expected.includes(n))) {
      expect(screen.queryByRole('button', { name })).not.toBeInTheDocument()
    }
  })

  it('hiện snapshot, khách đặt; dòng sách liên kết tới trang sửa sách (kể cả sách đã ẩn)', async () => {
    vi.mocked(getAdminOrder).mockResolvedValue(
      makeAdminOrder({
        items: [makeOrderItem(), makeOrderItem({ book_id: 9, book_title: 'Sách Đã Ẩn', book_slug: null })],
      }),
    )
    renderApp(`/admin/orders/${CODE}`)

    expect(await screen.findByRole('link', { name: 'Đắc Nhân Tâm' })).toHaveAttribute('href', '/admin/books/5')
    expect(getAdminOrder).toHaveBeenCalledWith(CODE)
    expect(screen.getByRole('link', { name: 'Sách Đã Ẩn' })).toHaveAttribute('href', '/admin/books/9')
    const customer = screen.getByRole('region', { name: 'Khách đặt' })
    expect(within(customer).getByText('Nguyễn An')).toBeInTheDocument()
    expect(within(customer).getByText('customer@example.com')).toBeInTheDocument()
    expect(screen.getByText('12 Trần Phú, Hà Đông, Hà Nội')).toBeInTheDocument()
    expect(screen.getByText('202.000đ')).toBeInTheDocument()
  })

  it('đơn hoàn thành: không có nút "Đánh giá" (chỉ trang khách có)', async () => {
    vi.mocked(getAdminOrder).mockResolvedValue(makeAdminOrder({ status: 'completed' }))
    renderApp(`/admin/orders/${CODE}`)

    expect(await screen.findByRole('link', { name: 'Đắc Nhân Tâm' })).toBeInTheDocument()
    // Thanh bên quản trị có mục "Đánh giá": chỉ xét trong khối sách của đơn
    const items = screen.getByRole('region', { name: 'Sách đã đặt' })
    expect(within(items).queryByRole('link', { name: /Đánh giá/ })).not.toBeInTheDocument()
    expect(within(items).queryByText('Đánh giá')).not.toBeInTheDocument()
  })

  it('xác nhận đơn: gửi confirmed, cập nhật trạng thái và nút', async () => {
    const user = userEvent.setup()
    vi.mocked(getAdminOrder).mockResolvedValue(makeAdminOrder())
    vi.mocked(updateAdminOrderStatus).mockResolvedValue(makeAdminOrder({ status: 'confirmed' }))
    renderApp(`/admin/orders/${CODE}`)

    await user.click(await screen.findByRole('button', { name: 'Xác nhận đơn' }))

    expect(updateAdminOrderStatus).toHaveBeenCalledWith(CODE, 'confirmed')
    expect(await screen.findByText('Đã chuyển đơn sang "Đã xác nhận"')).toBeInTheDocument()
    expect(screen.getByText('Đã xác nhận')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Giao hàng' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Xác nhận đơn' })).not.toBeInTheDocument()
  })

  it('hủy đơn phải qua hộp xác nhận', async () => {
    const user = userEvent.setup()
    vi.mocked(getAdminOrder).mockResolvedValue(makeAdminOrder({ status: 'confirmed' }))
    vi.mocked(updateAdminOrderStatus).mockResolvedValue(
      makeAdminOrder({ status: 'cancelled', cancelled_at: '2027-01-15T08:00:00Z' }),
    )
    renderApp(`/admin/orders/${CODE}`)

    await user.click(await screen.findByRole('button', { name: 'Hủy đơn' }))
    const dialog = screen.getByRole('dialog', { name: 'Hủy đơn hàng?' })
    expect(dialog).toHaveTextContent('tồn kho')
    expect(updateAdminOrderStatus).not.toHaveBeenCalled()

    await user.click(within(dialog).getByRole('button', { name: 'Không hủy' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(updateAdminOrderStatus).not.toHaveBeenCalled()

    await user.click(screen.getByRole('button', { name: 'Hủy đơn' }))
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Hủy đơn' }))

    expect(updateAdminOrderStatus).toHaveBeenCalledWith(CODE, 'cancelled')
    expect(await screen.findByText('Đã hủy đơn hàng')).toBeInTheDocument()
    expect(screen.getByText('Hủy lúc 15/01/2027 15:00')).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Hủy đơn' })).not.toBeInTheDocument()
  })

  it('INVALID_STATUS_TRANSITION: báo trạng thái mới và tải lại đơn', async () => {
    const user = userEvent.setup()
    vi.mocked(getAdminOrder).mockResolvedValueOnce(makeAdminOrder())
    vi.mocked(getAdminOrder).mockResolvedValue(makeAdminOrder({ status: 'cancelled' }))
    vi.mocked(updateAdminOrderStatus).mockRejectedValue(
      apiError(400, 'INVALID_STATUS_TRANSITION', 'Không thể chuyển trạng thái.', {
        from: 'cancelled',
        to: 'confirmed',
      }),
    )
    renderApp(`/admin/orders/${CODE}`)

    await user.click(await screen.findByRole('button', { name: 'Xác nhận đơn' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Đơn vừa được chuyển sang "Đã hủy"')
    expect(await screen.findByText('Đã hủy')).toBeInTheDocument()
    expect(getAdminOrder).toHaveBeenCalledTimes(2)
    expect(screen.queryByRole('button', { name: 'Xác nhận đơn' })).not.toBeInTheDocument()
  })

  it('mã đơn không tồn tại → "Không tìm thấy đơn hàng"', async () => {
    vi.mocked(getAdminOrder).mockRejectedValue(apiError(404, 'NOT_FOUND', 'Không tìm thấy.'))
    renderApp('/admin/orders/DH000')

    expect(await screen.findByRole('heading', { name: 'Không tìm thấy đơn hàng' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Về danh sách đơn' })).toHaveAttribute('href', '/admin/orders')
  })
})
