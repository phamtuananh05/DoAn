import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { refreshSession } from '../api/auth'
import { getAuthors, getBooks, getCategories, getPublishers } from '../api/catalog'
import { searchBooks } from '../api/search'
import { resetBootstrapSession } from '../auth/bootstrap'
import { setGuestPreferences } from '../lib/guestStorage'
import { apiError, makeBook, paginated, renderApp } from '../test/utils'
import type { SearchResponse } from '../types/search'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/recommendations')
vi.mock('../api/search')

beforeEach(() => {
  resetBootstrapSession()
  vi.mocked(refreshSession).mockRejectedValue(new Error('401'))
  setGuestPreferences({ category_ids: [], answered: true })
  vi.mocked(getCategories).mockResolvedValue([
    { id: 1, name: 'Văn học', slug: 'van-hoc' },
    { id: 2, name: 'Kỹ năng sống', slug: 'ky-nang-song' },
  ])
  vi.mocked(getPublishers).mockResolvedValue([
    { id: 2, name: 'NXB Trẻ' },
    { id: 3, name: 'NXB Kim Đồng' },
  ])
  vi.mocked(getBooks).mockResolvedValue(paginated([makeBook()]))
})

function searchResponse(): SearchResponse {
  return {
    ...paginated([makeBook()]),
    did_you_mean: null,
    fallback: null,
    recommendations_source: null,
    recommendations: [],
  }
}

function lastBooksCall() {
  return vi.mocked(getBooks).mock.calls.at(-1)?.[0]
}

describe('trang danh sách sách', () => {
  it('đọc bộ lọc từ URL và gửi đúng tham số', async () => {
    const { router } = renderApp('/books?category=van-hoc&ordering=price')

    expect(await screen.findByRole('link', { name: /Đắc Nhân Tâm/ })).toBeInTheDocument()
    expect(getBooks).toHaveBeenCalledWith({ category: 'van-hoc', ordering: 'price' })
    expect(await screen.findByRole('heading', { level: 1, name: 'Văn học' })).toBeInTheDocument()
    expect(screen.getByLabelText('Sắp xếp theo')).toHaveValue('price')
    expect(router.state.location.search).toBe('?category=van-hoc&ordering=price')
  })

  it('liên kết cũ có từ khóa chuyển sang trang kết quả tìm kiếm, chỉ giữ thể loại', async () => {
    vi.mocked(searchBooks).mockResolvedValue(searchResponse())
    const { router } = renderApp('/books?q=x&category=van-hoc&in_stock=true')

    await waitFor(() => expect(router.state.location.pathname).toBe('/search'))
    expect(router.state.location.search).toBe('?q=x&category=van-hoc')
    expect(await screen.findByRole('heading', { level: 1, name: 'Kết quả tìm kiếm cho “x”' })).toBeInTheDocument()
    await waitFor(() => expect(searchBooks).toHaveBeenCalledWith({ q: 'x', category: 'van-hoc', page: 1 }))
    expect(getBooks).not.toHaveBeenCalled()
  })

  it('đổi bộ lọc thì cập nhật URL và về trang 1', async () => {
    const user = userEvent.setup()
    vi.mocked(getBooks).mockResolvedValue(paginated([makeBook()], 100))
    const { router } = renderApp('/books?category=van-hoc&page=3')
    await screen.findByRole('link', { name: /Đắc Nhân Tâm/ })
    expect(getBooks).toHaveBeenCalledWith({ category: 'van-hoc', page: 3 })

    await user.selectOptions(await screen.findByLabelText('Nhà xuất bản'), 'NXB Trẻ')

    await waitFor(() => expect(lastBooksCall()).toEqual({ category: 'van-hoc', publisher: '2' }))
    const params = new URLSearchParams(router.state.location.search)
    expect(params.get('publisher')).toBe('2')
    expect(params.has('page')).toBe(false)
  })

  it('sắp xếp, còn hàng, mốc giá đều nằm trên URL', async () => {
    const user = userEvent.setup()
    const { router } = renderApp('/books')
    await screen.findByRole('link', { name: /Đắc Nhân Tâm/ })

    await user.selectOptions(screen.getByLabelText('Sắp xếp theo'), 'Bán chạy')
    await user.click(screen.getByLabelText('Chỉ sách còn hàng'))
    await user.click(screen.getByRole('button', { name: 'Dưới 100.000đ' }))

    await waitFor(() =>
      expect(lastBooksCall()).toEqual({ ordering: '-sold_count', in_stock: 'true', max_price: '100000' }),
    )
    expect(screen.getByRole('button', { name: 'Dưới 100.000đ' })).toHaveAttribute('aria-pressed', 'true')
    expect(new URLSearchParams(router.state.location.search).get('in_stock')).toBe('true')
  })

  it('ô tự nhập giá: kiểm tra từ ≤ đến trước khi gửi', async () => {
    const user = userEvent.setup()
    renderApp('/books')
    await screen.findByRole('link', { name: /Đắc Nhân Tâm/ })

    await user.type(screen.getByLabelText('Giá từ'), '300000')
    await user.type(screen.getByLabelText('Giá đến'), '100000')
    await user.click(screen.getByRole('button', { name: 'Áp dụng giá' }))
    expect(screen.getByText('Giá từ phải nhỏ hơn hoặc bằng giá đến.')).toBeInTheDocument()
    expect(getBooks).toHaveBeenCalledTimes(1)

    await user.clear(screen.getByLabelText('Giá đến'))
    await user.type(screen.getByLabelText('Giá đến'), '400000')
    await user.click(screen.getByRole('button', { name: 'Áp dụng giá' }))
    await waitFor(() => expect(lastBooksCall()).toEqual({ min_price: '300000', max_price: '400000' }))
  })

  it('không có kết quả: thông báo rỗng, "Xóa bộ lọc" giữ cách sắp xếp', async () => {
    const user = userEvent.setup()
    vi.mocked(getBooks).mockResolvedValue(paginated([]))
    const { router } = renderApp('/books?ordering=price&in_stock=true&category=van-hoc')

    expect(await screen.findByRole('heading', { name: 'Không tìm thấy sách phù hợp' })).toBeInTheDocument()
    await user.click(screen.getAllByRole('button', { name: 'Xóa bộ lọc' })[0])

    await waitFor(() => expect(router.state.location.search).toBe('?ordering=price'))
    expect(lastBooksCall()).toEqual({ ordering: 'price' })
  })

  it('tham số sai (400) thì bỏ tham số đó và tải lại', async () => {
    vi.mocked(getBooks)
      .mockRejectedValueOnce(
        apiError(400, 'VALIDATION_ERROR', 'Dữ liệu không hợp lệ.', { min_price: ['Giá không hợp lệ.'] }),
      )
      .mockResolvedValue(paginated([makeBook()]))
    const { router } = renderApp('/books?min_price=-5&category=van-hoc')

    expect(await screen.findByRole('link', { name: /Đắc Nhân Tâm/ })).toBeInTheDocument()
    expect(router.state.location.search).toBe('?category=van-hoc')
    expect(lastBooksCall()).toEqual({ category: 'van-hoc' })
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('lỗi mạng thì hiện nút thử lại', async () => {
    const user = userEvent.setup()
    vi.mocked(getBooks).mockRejectedValueOnce(new Error('mạng lỗi')).mockResolvedValue(paginated([makeBook()]))
    renderApp('/books')

    await user.click(await screen.findByRole('button', { name: 'Thử lại' }))
    expect(await screen.findByRole('link', { name: /Đắc Nhân Tâm/ })).toBeInTheDocument()
  })

  it('tìm tác giả chờ người dùng ngừng gõ, chọn xong thành chip có nút xóa', async () => {
    const user = userEvent.setup()
    vi.mocked(getAuthors).mockResolvedValue(paginated([{ id: 12, name: 'Nguyễn Nhật Ánh' }]))
    const { router } = renderApp('/books')
    await screen.findByRole('link', { name: /Đắc Nhân Tâm/ })

    await user.type(screen.getByLabelText('Tác giả'), 'nguyen')
    expect(getAuthors).not.toHaveBeenCalled()

    await user.click(await screen.findByRole('button', { name: 'Nguyễn Nhật Ánh' }))
    // Gõ 6 ký tự nhưng chỉ gọi API một lần
    expect(getAuthors).toHaveBeenCalledTimes(1)
    expect(getAuthors).toHaveBeenCalledWith('nguyen')

    const remove = await screen.findByRole('button', { name: 'Bỏ lọc tác giả Nguyễn Nhật Ánh' })
    expect(new URLSearchParams(router.state.location.search).get('author')).toBe('12')
    await waitFor(() => expect(lastBooksCall()).toEqual({ author: '12' }))

    await user.click(remove)
    await waitFor(() => expect(router.state.location.search).toBe(''))
    expect(screen.getByLabelText('Tác giả')).toBeInTheDocument()
  })

  it('tải lại trang có author: tên tác giả lấy từ sách trong kết quả', async () => {
    renderApp('/books?author=2')

    expect(await screen.findByRole('button', { name: 'Bỏ lọc tác giả Dale Carnegie' })).toBeInTheDocument()
  })

  it('phân trang: bấm trang 2 thì gửi page=2', async () => {
    const user = userEvent.setup()
    vi.mocked(getBooks).mockResolvedValue(paginated([makeBook()], 45))
    const { router } = renderApp('/books')
    await screen.findByRole('link', { name: /Đắc Nhân Tâm/ })

    await user.click(screen.getByRole('button', { name: 'Trang 2' }))

    await waitFor(() => expect(lastBooksCall()).toEqual({ page: 2 }))
    expect(router.state.location.search).toBe('?page=2')
  })

  it('điện thoại: bộ lọc mở trong hộp thoại', async () => {
    const user = userEvent.setup()
    renderApp('/books?in_stock=true')
    await screen.findByRole('link', { name: /Đắc Nhân Tâm/ })

    await user.click(screen.getByRole('button', { name: 'Bộ lọc (1)' }))

    expect(screen.getByRole('dialog', { name: 'Bộ lọc' })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Xem 1 kết quả' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })
})
