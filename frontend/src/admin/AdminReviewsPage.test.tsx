import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getAdminBook } from '../api/admin/books'
import { getAdminReviews, setAdminReviewVisible } from '../api/admin/reviews'
import { getMe, refreshSession } from '../api/auth'
import { resetBootstrapSession } from '../auth/bootstrap'
import { apiError, makeBook, makeUser, paginated, renderApp } from '../test/utils'
import type { AdminBookDetail, AdminReview } from '../types/admin'
// Nạp sẵn trang tải riêng (React.lazy): lần biên dịch đầu có thể lâu hơn thời gian chờ của findBy
import './AdminReviewsPage'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/admin/books')
vi.mock('../api/admin/reviews')

const XSS = '<img src=x onerror="alert(1)">'

function makeReview(overrides: Partial<AdminReview> = {}): AdminReview {
  return {
    id: 1,
    rating: 4,
    comment: 'Sách hay.',
    is_visible: true,
    created_at: '2027-01-15T07:30:00Z',
    updated_at: '2027-01-15T07:30:00Z',
    user: { id: 2, email: 'customer@example.com', full_name: 'Nguyễn An' },
    book: { id: 5, title: 'Đắc Nhân Tâm', slug: 'dac-nhan-tam' },
    ...overrides,
  }
}

const BOOK: AdminBookDetail = {
  ...makeBook(),
  publisher: { id: 3, name: 'NXB Trẻ' },
  categories: [],
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
  description: '',
  publish_year: null,
  pages: null,
}

const EMPTY = { is_visible: '', book: '', page: undefined }

beforeEach(() => {
  resetBootstrapSession()
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser('admin'))
  vi.mocked(getAdminBook).mockResolvedValue(BOOK)
})

describe('quản lý đánh giá', () => {
  it('hiện sách (liên kết trang sửa), người viết, sao, bình luận, trạng thái', async () => {
    vi.mocked(getAdminReviews).mockResolvedValue(paginated([makeReview()]))
    renderApp('/admin/reviews')

    const link = await screen.findByRole('link', { name: 'Đắc Nhân Tâm' })
    expect(link).toHaveAttribute('href', '/admin/books/5')
    expect(getAdminReviews).toHaveBeenCalledWith(EMPTY)
    const row = link.closest('tr') as HTMLElement
    expect(within(row).getByText('Nguyễn An')).toBeInTheDocument()
    expect(within(row).getByRole('img', { name: '4.0 trên 5 sao' })).toBeInTheDocument()
    expect(within(row).getByText('Sách hay.')).toBeInTheDocument()
    expect(within(row).getByText('Đang hiện')).toBeInTheDocument()
    // Không có ô tìm kiếm: API đánh giá không hỗ trợ ?search=
    expect(screen.queryByRole('searchbox')).not.toBeInTheDocument()
  })

  it('ẩn đánh giá gửi is_visible=false, dòng cập nhật; hiện lại được', async () => {
    const user = userEvent.setup()
    vi.mocked(getAdminReviews).mockResolvedValue(paginated([makeReview()]))
    vi.mocked(setAdminReviewVisible)
      .mockResolvedValueOnce(makeReview({ is_visible: false }))
      .mockResolvedValueOnce(makeReview({ is_visible: true }))
    renderApp('/admin/reviews')

    await user.click(await screen.findByRole('button', { name: /^Ẩn đánh giá của customer@example.com/ }))

    expect(setAdminReviewVisible).toHaveBeenCalledWith(1, false)
    expect(await screen.findByText('Đã ẩn đánh giá')).toBeInTheDocument()
    const row = screen.getByRole('link', { name: 'Đắc Nhân Tâm' }).closest('tr') as HTMLElement
    expect(within(row).getByText('Đã ẩn')).toBeInTheDocument()

    await user.click(within(row).getByRole('button', { name: /^Hiện đánh giá/ }))
    expect(setAdminReviewVisible).toHaveBeenLastCalledWith(1, true)
    expect(await within(row).findByText('Đang hiện')).toBeInTheDocument()
  })

  it('lỗi khi ẩn: toast lỗi, dòng giữ nguyên', async () => {
    const user = userEvent.setup()
    vi.mocked(getAdminReviews).mockResolvedValue(paginated([makeReview()]))
    vi.mocked(setAdminReviewVisible).mockRejectedValue(apiError(404, 'NOT_FOUND', 'Không tìm thấy đánh giá.'))
    renderApp('/admin/reviews')

    await user.click(await screen.findByRole('button', { name: /^Ẩn đánh giá/ }))

    expect(await screen.findByText('Không tìm thấy đánh giá.')).toBeInTheDocument()
    const row = screen.getByRole('link', { name: 'Đắc Nhân Tâm' }).closest('tr') as HTMLElement
    expect(within(row).getByText('Đang hiện')).toBeInTheDocument()
  })

  it('?book=5: lọc theo sách, chip hiện tên sách, bỏ lọc được', async () => {
    const user = userEvent.setup()
    vi.mocked(getAdminReviews).mockResolvedValue(paginated([makeReview()]))
    const { router } = renderApp('/admin/reviews?book=5')

    expect(await screen.findByText('Sách: Đắc Nhân Tâm')).toBeInTheDocument()
    expect(getAdminBook).toHaveBeenCalledWith(5)
    expect(getAdminReviews).toHaveBeenCalledWith({ ...EMPTY, book: '5' })

    await user.click(screen.getByRole('button', { name: 'Bỏ lọc theo sách' }))

    await waitFor(() => expect(getAdminReviews).toHaveBeenLastCalledWith(EMPTY))
    expect(router.state.location.search).toBe('')
    expect(screen.queryByText(/^Sách:/)).not.toBeInTheDocument()
  })

  it('không lấy được tên sách thì chip hiện mã sách', async () => {
    vi.mocked(getAdminReviews).mockResolvedValue(paginated([]))
    vi.mocked(getAdminBook).mockRejectedValue(apiError(404, 'NOT_FOUND'))
    renderApp('/admin/reviews?book=99')

    expect(await screen.findByText('Sách: #99')).toBeInTheDocument()
    expect(await screen.findByText('Không có kết quả phù hợp')).toBeInTheDocument()
  })

  it('mã sách sai: báo lỗi, không gọi API', async () => {
    renderApp('/admin/reviews?book=abc')

    expect(await screen.findByText('Mã sách trong bộ lọc không hợp lệ.')).toBeInTheDocument()
    expect(getAdminReviews).not.toHaveBeenCalled()
    expect(getAdminBook).not.toHaveBeenCalled()
  })

  it('lọc trạng thái Đã ẩn gửi is_visible=false', async () => {
    const user = userEvent.setup()
    vi.mocked(getAdminReviews).mockResolvedValue(paginated([makeReview()]))
    renderApp('/admin/reviews')
    await screen.findByRole('link', { name: 'Đắc Nhân Tâm' })

    await user.selectOptions(screen.getByRole('combobox', { name: 'Trạng thái' }), 'false')

    await waitFor(() => expect(getAdminReviews).toHaveBeenLastCalledWith({ ...EMPTY, is_visible: 'false' }))
  })

  it('bình luận chứa HTML hiển thị nguyên văn', async () => {
    vi.mocked(getAdminReviews).mockResolvedValue(paginated([makeReview({ comment: XSS })]))
    renderApp('/admin/reviews')

    expect(await screen.findByText(XSS)).toBeInTheDocument()
    expect(document.querySelector('img')).toBeNull()
  })

  it('bình luận dài được rút gọn, "Xem thêm" hiện đủ', async () => {
    const user = userEvent.setup()
    const long = `${'Rất hay. '.repeat(30)}KẾT THÚC`
    vi.mocked(getAdminReviews).mockResolvedValue(paginated([makeReview({ comment: long })]))
    renderApp('/admin/reviews')

    const more = await screen.findByRole('button', { name: 'Xem thêm' })
    expect(screen.queryByText(/KẾT THÚC/)).not.toBeInTheDocument()

    await user.click(more)

    expect(screen.getByText(/KẾT THÚC/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Thu gọn' })).toHaveAttribute('aria-expanded', 'true')
  })
})
