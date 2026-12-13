import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getAdminOrders } from '../api/admin/orders'
import { getMe, refreshSession } from '../api/auth'
import { resetBootstrapSession } from '../auth/bootstrap'
import { makeOrderItem, makeUser, paginated, renderApp } from '../test/utils'
import type { AdminOrder } from '../types/admin'
// Nạp sẵn trang tải riêng (React.lazy): lần biên dịch đầu có thể lâu hơn thời gian chờ của findBy
import './AdminOrdersPage'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/admin/orders')

const ORDER: AdminOrder = {
  code: 'DH20270115000123',
  status: 'shipping',
  created_at: '2027-01-15T07:30:00Z',
  total_amount: 202000,
  total_quantity: 2,
  items: [makeOrderItem()],
  recipient_name: 'Trần Bình',
  recipient_phone: '0912345678',
  user: { id: 2, email: 'customer@example.com', full_name: 'Nguyễn An' },
}

const EMPTY = { search: '', status: '', from: '', to: '', page: undefined }

beforeEach(() => {
  resetBootstrapSession()
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser('admin'))
  vi.mocked(getAdminOrders).mockResolvedValue(paginated([ORDER]))
})

describe('danh sách đơn quản trị', () => {
  it('hiện mã đơn, khách, người nhận, tổng, trạng thái', async () => {
    renderApp('/admin/orders')

    const link = await screen.findByRole('link', { name: ORDER.code })
    expect(link).toHaveAttribute('href', `/admin/orders/${ORDER.code}`)
    expect(getAdminOrders).toHaveBeenCalledWith(EMPTY)
    const row = link.closest('tr') as HTMLElement
    expect(within(row).getByText('Nguyễn An')).toBeInTheDocument()
    expect(within(row).getByText('Trần Bình')).toBeInTheDocument()
    expect(within(row).getByText('0912345678')).toBeInTheDocument()
    expect(within(row).getByText('15/01/2027 14:30')).toBeInTheDocument()
    expect(within(row).getByText('202.000đ')).toBeInTheDocument()
    expect(within(row).getByText('Đang giao')).toBeInTheDocument()
  })

  it('lọc trạng thái và tìm gửi đúng tham số, lên URL', async () => {
    const user = userEvent.setup()
    const { router } = renderApp('/admin/orders?page=2')
    await screen.findByRole('link', { name: ORDER.code })

    await user.selectOptions(screen.getByRole('combobox', { name: 'Trạng thái' }), 'pending')
    await waitFor(() => expect(getAdminOrders).toHaveBeenLastCalledWith({ ...EMPTY, status: 'pending' }))
    expect(router.state.location.search).toBe('?status=pending')

    await user.type(screen.getByRole('searchbox', { name: 'Tìm đơn hàng' }), '0912{Enter}')
    await waitFor(() =>
      expect(getAdminOrders).toHaveBeenLastCalledWith({ ...EMPTY, status: 'pending', search: '0912' }),
    )
  })

  it('lọc ngày gửi from, to riêng từng đầu', async () => {
    renderApp('/admin/orders')
    await screen.findByRole('link', { name: ORDER.code })

    fireEvent.change(screen.getByLabelText('Từ ngày'), { target: { value: '2027-01-01' } })
    await waitFor(() => expect(getAdminOrders).toHaveBeenLastCalledWith({ ...EMPTY, from: '2027-01-01' }))

    fireEvent.change(screen.getByLabelText('Từ ngày'), { target: { value: '' } })
    fireEvent.change(screen.getByLabelText('Đến ngày'), { target: { value: '2027-01-31' } })
    await waitFor(() => expect(getAdminOrders).toHaveBeenLastCalledWith({ ...EMPTY, to: '2027-01-31' }))
  })

  it('từ ngày sau đến ngày: báo lỗi, không gọi API', async () => {
    renderApp('/admin/orders?from=2027-02-01&to=2027-01-01')

    expect(await screen.findByText('Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.')).toBeInTheDocument()
    expect(screen.getByLabelText('Đến ngày')).toHaveAttribute('aria-invalid', 'true')
    expect(getAdminOrders).not.toHaveBeenCalled()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it('không có kết quả với bộ lọc → "Không có kết quả phù hợp"', async () => {
    vi.mocked(getAdminOrders).mockResolvedValue(paginated([]))
    renderApp('/admin/orders?status=completed')

    expect(await screen.findByText('Không có kết quả phù hợp')).toBeInTheDocument()
  })
})
