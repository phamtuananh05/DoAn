import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getStatsOrdersByStatus, getStatsOverview, getStatsRevenue, getStatsTopBooks } from '../api/admin/stats'
import { getMe, refreshSession } from '../api/auth'
import { resetBootstrapSession } from '../auth/bootstrap'
import { addDays, todayInVietnam } from '../lib/dateRange'
import { apiError, makeUser, renderApp } from '../test/utils'
import type { OrderStatusCount, StatsOverview, TopBookStat } from '../types/admin'
// Nạp sẵn trang tải riêng (React.lazy): lần biên dịch đầu có thể lâu hơn thời gian chờ của findBy
import './AdminHomePage'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/admin/stats')

const OVERVIEW: StatsOverview = {
  period: { from: '2026-12-01', to: '2026-12-10' },
  previous_period: { from: '2026-11-21', to: '2026-11-30' },
  revenue: { value: 150000, previous: 100000, change_percent: 50.0 },
  orders: { value: 12, previous: 0, change_percent: null },
  new_customers: { value: 3, previous: 4, change_percent: -25.0 },
  books: 120,
}

const TOP_BOOKS: TopBookStat[] = [
  {
    book: { id: 1, title: 'Đắc Nhân Tâm', slug: 'dac-nhan-tam', cover_image: null, is_active: true },
    quantity: 5,
    revenue: 430000,
  },
  {
    book: { id: 7, title: 'Nhà Giả Kim', slug: 'nha-gia-kim', cover_image: null, is_active: false },
    quantity: 3,
    revenue: 237000,
  },
]

const STATUSES: OrderStatusCount[] = [
  { status: 'pending', count: 2 },
  { status: 'confirmed', count: 0 },
  { status: 'shipping', count: 1 },
  { status: 'completed', count: 7 },
  { status: 'cancelled', count: 4 },
]

beforeEach(() => {
  resetBootstrapSession()
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser('admin'))
  vi.mocked(getStatsOverview).mockResolvedValue(OVERVIEW)
  vi.mocked(getStatsRevenue).mockResolvedValue([
    { period: '2026-12-01', revenue: 150000, orders: 2 },
    { period: '2026-12-02', revenue: 0, orders: 0 },
  ])
  vi.mocked(getStatsTopBooks).mockResolvedValue(TOP_BOOKS)
  vi.mocked(getStatsOrdersByStatus).mockResolvedValue(STATUSES)
})

function panel(title: string): HTMLElement {
  return screen.getByRole('region', { name: title })
}

async function showTable(title: string): Promise<HTMLElement> {
  const user = userEvent.setup()
  const region = await waitFor(() => panel(title))
  await user.click(await within(region).findByRole('button', { name: 'Bảng' }))
  return within(region).getByRole('table')
}

function rowTexts(table: HTMLElement): string[][] {
  return within(table)
    .getAllByRole('row')
    .slice(1)
    .map((row) => within(row).getAllByRole('cell').map((cell) => cell.textContent ?? ''))
}

describe('bảng điều khiển thống kê', () => {
  it('mặc định không gửi from/to (30 ngày gần nhất)', async () => {
    renderApp('/admin')

    await screen.findByText('150.000đ', { selector: 'p' })
    expect(getStatsOverview).toHaveBeenCalledWith({})
    expect(getStatsRevenue).toHaveBeenCalledWith({}, 'day')
    expect(getStatsTopBooks).toHaveBeenCalledWith({}, 10)
    expect(getStatsOrdersByStatus).toHaveBeenCalled()
    expect(screen.getByRole('button', { name: '30 ngày' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByText(/Từ 01\/12\/2026 đến 10\/12\/2026/)).toBeInTheDocument()
  })

  it('ô số liệu: % dương, âm đúng định dạng; kỳ trước bằng 0 → "—"', async () => {
    renderApp('/admin')

    const cards = await screen.findByRole('region', { name: 'Số liệu tổng quan' })
    const revenue = within(cards).getByText('Doanh thu').parentElement as HTMLElement
    expect(within(revenue).getByText('+50,0%')).toHaveClass('text-success')
    expect(within(revenue).getByText('Kỳ trước: 100.000đ')).toBeInTheDocument()

    const orders = within(cards).getByText('Đơn hàng').parentElement as HTMLElement
    const dash = within(orders).getByText('—')
    expect(dash).toHaveAttribute('title', 'Kỳ trước bằng 0')
    expect(orders).not.toHaveTextContent('0,0%')
    expect(orders).not.toHaveTextContent('∞')

    const customers = within(cards).getByText('Khách hàng mới').parentElement as HTMLElement
    expect(within(customers).getByText('−25,0%')).toHaveClass('text-danger')

    const books = within(cards).getByText('Sách đang bán').parentElement as HTMLElement
    expect(books).toHaveTextContent('120')
    expect(books).not.toHaveTextContent('Kỳ trước')
  })

  it('chế độ Bảng của doanh thu hiện từng kỳ, doanh thu và số đơn', async () => {
    renderApp('/admin')

    const table = await showTable('Doanh thu theo thời gian')
    expect(rowTexts(table)).toEqual([
      ['01/12/2026', '150.000đ', '2'],
      ['02/12/2026', '0đ', '0'],
    ])
    expect(screen.getByText('Tổng 150.000đ từ 2 đơn hoàn thành')).toBeInTheDocument()
  })

  it('chế độ Bảng của sách bán chạy xếp theo hạng, sách đã ẩn có nhãn', async () => {
    renderApp('/admin')

    const table = await showTable('Sách bán chạy')
    const rows = rowTexts(table)
    expect(rows[0]).toEqual(['1', expect.stringContaining('Đắc Nhân Tâm'), '5', '430.000đ'])
    expect(rows[1]).toEqual(['2', expect.stringContaining('Nhà Giả Kim'), '3', '237.000đ'])
    expect(rows[1][1]).toContain('Đã ẩn')
    expect(rows[0][1]).not.toContain('Đã ẩn')
    expect(within(table).getByRole('link', { name: 'Nhà Giả Kim' })).toHaveAttribute('href', '/admin/books/7')
  })

  it('chế độ Bảng của đơn theo trạng thái có đủ 5 trạng thái theo thứ tự', async () => {
    renderApp('/admin')

    const table = await showTable('Đơn theo trạng thái')
    expect(rowTexts(table)).toEqual([
      ['Chờ xác nhận', '2'],
      ['Đã xác nhận', '0'],
      ['Đang giao', '1'],
      ['Hoàn thành', '7'],
      ['Đã hủy', '4'],
    ])
  })

  it('khoảng 400 ngày tự xem doanh thu theo tháng, tắt "Theo ngày"', async () => {
    renderApp('/admin?from=2025-01-01&to=2026-02-04')

    await screen.findByText('150.000đ', { selector: 'p' })
    const range = { from: '2025-01-01', to: '2026-02-04' }
    expect(getStatsRevenue).toHaveBeenCalledWith(range, 'month')
    expect(getStatsRevenue).not.toHaveBeenCalledWith(range, 'day')
    expect(getStatsOverview).toHaveBeenCalledWith(range)
    expect(getStatsTopBooks).toHaveBeenCalledWith(range, 10)
    expect(screen.getByRole('button', { name: 'Theo ngày' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Theo tháng' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('khoảng ≤ 366 ngày cho chọn theo tháng', async () => {
    const user = userEvent.setup()
    renderApp('/admin?from=2026-01-01&to=2026-12-31')

    const byDay = await screen.findByRole('button', { name: 'Theo ngày' })
    expect(byDay).toBeEnabled()
    await user.click(screen.getByRole('button', { name: 'Theo tháng' }))

    await waitFor(() =>
      expect(getStatsRevenue).toHaveBeenLastCalledWith({ from: '2026-01-01', to: '2026-12-31' }, 'month'),
    )
  })

  it('nút 7 ngày gửi khoảng kết thúc hôm nay', async () => {
    const user = userEvent.setup()
    renderApp('/admin')

    await user.click(await screen.findByRole('button', { name: '7 ngày' }))

    const today = todayInVietnam()
    const range = { from: addDays(today, -6), to: today }
    await waitFor(() => expect(getStatsOverview).toHaveBeenLastCalledWith(range))
    expect(getStatsRevenue).toHaveBeenLastCalledWith(range, 'day')
    expect(screen.getByRole('button', { name: '7 ngày' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('tự chọn ngày: đủ hai ngày thì gửi; ngày bắt đầu sau ngày kết thúc thì báo lỗi', async () => {
    const user = userEvent.setup()
    renderApp('/admin')
    await screen.findByText('150.000đ', { selector: 'p' })
    vi.mocked(getStatsOverview).mockClear()

    await user.type(screen.getByLabelText('Từ ngày'), '2026-12-10')
    await user.type(screen.getByLabelText('Đến ngày'), '2026-12-01')
    await user.click(screen.getByRole('button', { name: 'Xem' }))
    expect(screen.getByText('Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.')).toBeInTheDocument()
    expect(getStatsOverview).not.toHaveBeenCalled()

    await user.clear(screen.getByLabelText('Từ ngày'))
    await user.type(screen.getByLabelText('Từ ngày'), '2026-11-01')
    await user.click(screen.getByRole('button', { name: 'Xem' }))
    await waitFor(() => expect(getStatsOverview).toHaveBeenCalledWith({ from: '2026-11-01', to: '2026-12-01' }))
  })

  it('from/to trên URL thiếu một đầu thì không gửi, báo khoảng không hợp lệ', async () => {
    renderApp('/admin?from=2026-12-01')

    expect(await screen.findByText(/Khoảng thời gian trên đường dẫn không hợp lệ/)).toBeInTheDocument()
    expect(getStatsOverview).toHaveBeenCalledWith({})
    expect(getStatsRevenue).toHaveBeenCalledWith({}, 'day')
  })

  it('một khối lỗi thì các khối khác vẫn hiện', async () => {
    vi.mocked(getStatsTopBooks).mockRejectedValue(apiError(500, 'SERVER_ERROR', 'Lỗi máy chủ.'))
    renderApp('/admin')

    const topBooks = await waitFor(() => panel('Sách bán chạy'))
    expect(await within(topBooks).findByText('Lỗi máy chủ.')).toBeInTheDocument()
    expect(within(topBooks).getByRole('button', { name: 'Thử lại' })).toBeInTheDocument()

    expect(screen.getByText('+50,0%')).toBeInTheDocument()
    expect(within(await showTable('Đơn theo trạng thái')).getAllByRole('row')).toHaveLength(6)
    expect(within(await showTable('Doanh thu theo thời gian')).getByText('01/12/2026')).toBeInTheDocument()
  })

  it('chưa có đơn hoàn thành thì khối doanh thu, sách bán chạy hiện trạng thái rỗng', async () => {
    vi.mocked(getStatsRevenue).mockResolvedValue([{ period: '2026-12-01', revenue: 0, orders: 0 }])
    vi.mocked(getStatsTopBooks).mockResolvedValue([])
    renderApp('/admin')

    expect(await screen.findByText('Chưa có doanh thu')).toBeInTheDocument()
    expect(screen.getByText('Chưa có sách bán ra')).toBeInTheDocument()
  })
})
