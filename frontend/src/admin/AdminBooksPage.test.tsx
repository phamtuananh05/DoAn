import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getAdminBooks, updateAdminBook } from '../api/admin/books'
import { getMe, refreshSession } from '../api/auth'
import { resetBootstrapSession } from '../auth/bootstrap'
import { apiError, makeBook, makeUser, paginated, renderApp } from '../test/utils'
import type { AdminBook, AdminBookDetail } from '../types/admin'
// Nạp sẵn trang tải riêng (React.lazy): lần biên dịch đầu có thể lâu hơn thời gian chờ của findBy
import './AdminBooksPage'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/admin/books')

function makeAdminBook(overrides: Partial<AdminBook> = {}): AdminBook {
  return {
    ...makeBook(),
    publisher: { id: 3, name: 'NXB Trẻ' },
    categories: [{ id: 1, name: 'Kỹ năng sống', slug: 'ky-nang-song' }],
    is_active: true,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    ...overrides,
  }
}

const LOW = makeAdminBook({ id: 5, title: 'Đắc Nhân Tâm', stock: 3, price: 86000 })
const PLENTY = makeAdminBook({ id: 6, slug: 'nha-gia-kim', title: 'Nhà Giả Kim', stock: 40, is_active: false })

beforeEach(() => {
  resetBootstrapSession()
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser('admin'))
})

function rowOf(title: string): HTMLElement {
  const row = screen.getByRole('link', { name: title }).closest('tr')
  if (!row) throw new Error(`Không có dòng ${title}`)
  return row
}

describe('danh sách sách quản trị', () => {
  it('hiện sách kể cả đã ẩn; tồn kho thấp được đánh dấu', async () => {
    vi.mocked(getAdminBooks).mockResolvedValue(paginated([LOW, PLENTY]))
    renderApp('/admin/books')

    expect(await screen.findByRole('link', { name: 'Đắc Nhân Tâm' })).toHaveAttribute('href', '/admin/books/5')
    expect(getAdminBooks).toHaveBeenCalledWith({ search: '', is_active: '', low_stock: '', page: undefined })
    const low = rowOf('Đắc Nhân Tâm')
    expect(within(low).getByText('86.000đ')).toBeInTheDocument()
    expect(within(low).getByTitle('Sắp hết hàng')).toHaveTextContent('3')
    expect(within(low).getByText('Đang bán')).toBeInTheDocument()
    const hidden = rowOf('Nhà Giả Kim')
    expect(within(hidden).queryByTitle('Sắp hết hàng')).not.toBeInTheDocument()
    expect(within(hidden).getByText('Đã ẩn')).toBeInTheDocument()
    expect(within(hidden).getByRole('button', { name: 'Hiện Nhà Giả Kim' })).toBeInTheDocument()
    expect(within(low).getByRole('link', { name: 'Đánh giá của Đắc Nhân Tâm' })).toHaveAttribute(
      'href',
      '/admin/reviews?book=5',
    )
  })

  it('lọc "Sắp hết hàng" gửi low_stock=true và đưa lên URL', async () => {
    const user = userEvent.setup()
    vi.mocked(getAdminBooks).mockResolvedValue(paginated([LOW]))
    const { router } = renderApp('/admin/books?page=2')

    await screen.findByRole('link', { name: 'Đắc Nhân Tâm' })
    await user.click(screen.getByRole('checkbox', { name: /Sắp hết hàng/ }))

    await waitFor(() =>
      expect(getAdminBooks).toHaveBeenLastCalledWith({ search: '', is_active: '', low_stock: 'true', page: undefined }),
    )
    expect(router.state.location.search).toBe('?low_stock=true')
  })

  it('lọc trạng thái Đã ẩn gửi is_active=false', async () => {
    const user = userEvent.setup()
    vi.mocked(getAdminBooks).mockResolvedValue(paginated([PLENTY]))
    renderApp('/admin/books')

    await screen.findByRole('link', { name: 'Nhà Giả Kim' })
    await user.selectOptions(screen.getByLabelText('Trạng thái'), 'Đã ẩn')

    await waitFor(() =>
      expect(getAdminBooks).toHaveBeenLastCalledWith({ search: '', is_active: 'false', low_stock: '', page: undefined }),
    )
  })

  it('tìm theo tên hoặc tác giả gửi search', async () => {
    const user = userEvent.setup()
    vi.mocked(getAdminBooks).mockResolvedValue(paginated([LOW]))
    renderApp('/admin/books')

    await screen.findByRole('link', { name: 'Đắc Nhân Tâm' })
    await user.type(screen.getByLabelText('Tìm sách'), 'dale carnegie')
    await user.click(screen.getByRole('button', { name: 'Tìm' }))

    await waitFor(() =>
      expect(getAdminBooks).toHaveBeenLastCalledWith({
        search: 'dale carnegie',
        is_active: '',
        low_stock: '',
        page: undefined,
      }),
    )
  })

  it('ẩn sách chỉ gửi {is_active: false}, cập nhật dòng, không tải lại', async () => {
    const user = userEvent.setup()
    vi.mocked(getAdminBooks).mockResolvedValue(paginated([LOW]))
    const updated: AdminBookDetail = {
      ...LOW,
      is_active: false,
      description: 'Mô tả',
      publish_year: null,
      pages: null,
    }
    vi.mocked(updateAdminBook).mockResolvedValue(updated)
    renderApp('/admin/books')

    await user.click(await screen.findByRole('button', { name: 'Ẩn Đắc Nhân Tâm' }))

    expect(updateAdminBook).toHaveBeenCalledWith(5, { is_active: false })
    expect(await screen.findByText('Đã ẩn sách "Đắc Nhân Tâm"')).toBeInTheDocument()
    const row = rowOf('Đắc Nhân Tâm')
    expect(within(row).getByText('Đã ẩn')).toBeInTheDocument()
    expect(within(row).getByRole('button', { name: 'Hiện Đắc Nhân Tâm' })).toBeInTheDocument()
    expect(getAdminBooks).toHaveBeenCalledTimes(1)
  })

  it('ẩn sách lỗi thì báo lỗi, dòng giữ nguyên', async () => {
    const user = userEvent.setup()
    vi.mocked(getAdminBooks).mockResolvedValue(paginated([LOW]))
    vi.mocked(updateAdminBook).mockRejectedValue(apiError(404, 'NOT_FOUND', 'Không tìm thấy sách.'))
    renderApp('/admin/books')

    await user.click(await screen.findByRole('button', { name: 'Ẩn Đắc Nhân Tâm' }))

    expect(await screen.findByText('Không tìm thấy sách.')).toBeInTheDocument()
    expect(within(rowOf('Đắc Nhân Tâm')).getByText('Đang bán')).toBeInTheDocument()
  })

  it('chưa có sách thì có nút thêm sách', async () => {
    vi.mocked(getAdminBooks).mockResolvedValue(paginated([]))
    renderApp('/admin/books')

    expect(await screen.findByRole('heading', { name: 'Chưa có sách nào' })).toBeInTheDocument()
    expect(screen.getAllByRole('link', { name: 'Thêm sách' })[0]).toHaveAttribute('href', '/admin/books/new')
  })
})
