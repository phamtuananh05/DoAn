import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getMe, refreshSession } from '../api/auth'
import { getBooks, getCategories, getPublishers } from '../api/catalog'
import { getEmptySearchSuggestions, searchBooks } from '../api/search'
import { resetBootstrapSession } from '../auth/bootstrap'
import { setGuestPreferences } from '../lib/guestStorage'
import { apiError, makeBook, makeUser, paginated, renderApp } from '../test/utils'
import type { SearchResponse } from '../types/search'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/recommendations')
vi.mock('../api/search')

const RESULT = makeBook({ id: 1, slug: 'tam-ly-hoc', title: 'Tâm Lý Học Đám Đông' })
const RECOMMENDED = makeBook({ id: 2, slug: 'nha-gia-kim', title: 'Nhà Giả Kim' })
const FALLBACK = makeBook({ id: 3, slug: 'tuoi-tre', title: 'Tuổi Trẻ Đáng Giá Bao Nhiêu' })

function response(overrides: Partial<SearchResponse> = {}): SearchResponse {
  return {
    ...paginated([RESULT]),
    did_you_mean: null,
    fallback: null,
    recommendations_source: 'hybrid',
    recommendations: [RECOMMENDED],
    ...overrides,
  }
}

function noResults(overrides: Partial<SearchResponse> = {}): SearchResponse {
  return response({
    ...paginated([]),
    fallback: { source: 'cb', results: [FALLBACK] },
    recommendations_source: null,
    recommendations: [],
    ...overrides,
  })
}

function lastSearchCall() {
  return vi.mocked(searchBooks).mock.calls.at(-1)?.[0]
}

function loggedInAsCustomer() {
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser('customer'))
}

beforeEach(() => {
  resetBootstrapSession()
  vi.mocked(refreshSession).mockRejectedValue(new Error('401'))
  setGuestPreferences({ category_ids: [], answered: true })
  vi.mocked(getCategories).mockResolvedValue([
    { id: 1, name: 'Văn học', slug: 'van-hoc' },
    { id: 2, name: 'Tâm lý', slug: 'tam-ly' },
  ])
  vi.mocked(getPublishers).mockResolvedValue([])
  vi.mocked(getBooks).mockResolvedValue(paginated([]))
  vi.mocked(getEmptySearchSuggestions).mockResolvedValue({
    recent_keywords: [],
    popular_keywords: ['đắc nhân tâm'],
    recommended_source: 'popularity',
    recommended_books: [],
  })
  vi.mocked(searchBooks).mockResolvedValue(response())
})

describe('trạng thái 3: có kết quả', () => {
  it('chuẩn hóa từ khóa trên URL, hiện số kết quả, lưới sách và "Có thể bạn cũng thích"', async () => {
    renderApp('/search?q=%20tam%20%20ly')

    expect(await screen.findByRole('link', { name: /Tâm Lý Học Đám Đông/ })).toBeInTheDocument()
    expect(searchBooks).toHaveBeenCalledWith({ q: 'tam ly', category: undefined, page: 1 })
    expect(screen.getByRole('heading', { level: 1, name: 'Kết quả tìm kiếm cho “tam ly”' })).toBeInTheDocument()
    expect(screen.getByText('1 cuốn sách')).toBeInTheDocument()

    const shelf = screen.getByRole('region', { name: 'Có thể bạn cũng thích' })
    expect(within(shelf).getByText('Dựa trên những sách bạn đã xem, mua và đánh giá')).toBeInTheDocument()
    expect(within(shelf).getByRole('link', { name: /Nhà Giả Kim/ })).toBeInTheDocument()
    expect(screen.queryByText('Không tìm thấy sách phù hợp')).not.toBeInTheDocument()
  })

  it('không có sách gợi ý thì ẩn khối "Có thể bạn cũng thích"', async () => {
    vi.mocked(searchBooks).mockResolvedValue(response({ recommendations: [] }))
    renderApp('/search?q=tam%20ly')

    await screen.findByRole('link', { name: /Tâm Lý Học Đám Đông/ })
    expect(screen.queryByRole('region', { name: 'Có thể bạn cũng thích' })).not.toBeInTheDocument()
  })
})

describe('có phải bạn muốn tìm', () => {
  it.each([
    ['có kết quả', response({ did_you_mean: 'Harry Potter' })],
    ['không có kết quả', noResults({ did_you_mean: 'Harry Potter' })],
  ])('%s: bấm liên kết thì tìm lại với từ khóa mới, giữ thể loại', async (_, first) => {
    const user = userEvent.setup()
    vi.mocked(searchBooks).mockResolvedValueOnce(first).mockResolvedValue(response())
    const { router } = renderApp('/search?q=harri%20poter&category=van-hoc')

    expect(await screen.findByText(/Có phải bạn muốn tìm/)).toBeInTheDocument()
    await user.click(screen.getByRole('link', { name: 'Harry Potter' }))

    expect(router.state.location.pathname).toBe('/search')
    expect(router.state.location.search).toBe('?q=Harry%20Potter&category=van-hoc')
    await waitFor(() => expect(lastSearchCall()).toEqual({ q: 'Harry Potter', category: 'van-hoc', page: 1 }))
    expect(await screen.findByRole('heading', { level: 1, name: 'Kết quả tìm kiếm cho “Harry Potter”' })).toBeInTheDocument()
  })
})

describe('trạng thái 4: không có kết quả', () => {
  it('fallback cb: thông báo rỗng và "Sách có nội dung gần với từ khóa"', async () => {
    vi.mocked(searchBooks).mockResolvedValue(noResults())
    renderApp('/search?q=xyz')

    expect(await screen.findByRole('heading', { name: 'Không tìm thấy sách phù hợp' })).toBeInTheDocument()
    const shelf = screen.getByRole('region', { name: 'Sách có nội dung gần với từ khóa' })
    expect(within(shelf).getByRole('link', { name: /Tuổi Trẻ Đáng Giá Bao Nhiêu/ })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Xem tất cả sách' })).toHaveAttribute('href', '/books')
    expect(screen.queryByRole('region', { name: 'Có thể bạn cũng thích' })).not.toBeInTheDocument()
    expect(screen.queryByRole('navigation', { name: /trang/i })).not.toBeInTheDocument()
  })

  it('fallback popularity: "Sách bán chạy"; có thể loại thì nút tìm trong tất cả thể loại', async () => {
    const user = userEvent.setup()
    vi.mocked(searchBooks).mockResolvedValue(noResults({ fallback: { source: 'popularity', results: [FALLBACK] } }))
    const { router } = renderApp('/search?q=xyz&category=van-hoc')

    expect(await screen.findByRole('region', { name: 'Sách bán chạy' })).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Sách có nội dung gần với từ khóa' })).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Tìm trong tất cả thể loại' }))
    expect(router.state.location.search).toBe('?q=xyz')
    await waitFor(() => expect(lastSearchCall()).toEqual({ q: 'xyz', category: undefined, page: 1 }))
  })
})

describe('lọc và phân trang', () => {
  it('chọn thể loại thì đặt category, bỏ page và tìm lại', async () => {
    const user = userEvent.setup()
    vi.mocked(searchBooks).mockResolvedValue(response({ count: 45 }))
    const { router } = renderApp('/search?q=tam&page=2')
    await screen.findByRole('link', { name: /Tâm Lý Học Đám Đông/ })
    expect(searchBooks).toHaveBeenCalledWith({ q: 'tam', category: undefined, page: 2 })

    await user.selectOptions(await screen.findByLabelText('Thể loại'), 'Tâm lý')

    expect(router.state.location.search).toBe('?q=tam&category=tam-ly')
    await waitFor(() => expect(lastSearchCall()).toEqual({ q: 'tam', category: 'tam-ly', page: 1 }))

    await user.selectOptions(screen.getByLabelText('Thể loại'), 'Tất cả thể loại')
    expect(router.state.location.search).toBe('?q=tam')
  })

  it('phân trang 20 sách/trang, chuyển trang ghi page trên URL', async () => {
    const user = userEvent.setup()
    vi.mocked(searchBooks).mockResolvedValue(response({ count: 45 }))
    const { router } = renderApp('/search?q=tam')
    await screen.findByRole('link', { name: /Tâm Lý Học Đám Đông/ })

    await user.click(screen.getByRole('button', { name: 'Trang 3' }))

    expect(router.state.location.search).toBe('?q=tam&page=3')
    await waitFor(() => expect(lastSearchCall()).toEqual({ q: 'tam', category: undefined, page: 3 }))
  })
})

describe('tham số và lỗi', () => {
  it.each(['/search', '/search?q=%20%20'])('thiếu từ khóa (%s) thì chuyển tới /books', async (path) => {
    const { router } = renderApp(path)

    await waitFor(() => expect(router.state.location.pathname).toBe('/books'))
    expect(searchBooks).not.toHaveBeenCalled()
  })

  it('thiếu từ khóa nhưng có thể loại thì giữ thể loại', async () => {
    const { router } = renderApp('/search?category=van-hoc')

    await waitFor(() => expect(router.state.location.pathname).toBe('/books'))
    expect(router.state.location.search).toBe('?category=van-hoc')
  })

  it.each([
    [
      '400 VALIDATION_ERROR',
      apiError(400, 'VALIDATION_ERROR', 'Từ khóa tối đa 100 ký tự.', { q: ['Tối đa 100 ký tự.'] }),
      'Từ khóa tối đa 100 ký tự.',
    ],
    // 429: câu theo retry_after của server (lib/apiMessages.ts)
    [
      '429',
      apiError(429, 'TOO_MANY_REQUESTS', 'Too many requests', { retry_after: 10 }),
      'Bạn thử quá nhiều lần. Vui lòng thử lại sau 10 giây.',
    ],
  ])('lỗi %s hiện thông báo và nút "Thử lại"', async (_, error, message) => {
    const user = userEvent.setup()
    vi.mocked(searchBooks).mockRejectedValueOnce(error).mockResolvedValue(response())
    renderApp('/search?q=abc')

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(message)
    await user.click(within(alert).getByRole('button', { name: 'Thử lại' }))
    expect(await screen.findByRole('link', { name: /Tâm Lý Học Đám Đông/ })).toBeInTheDocument()
  })

  it('trang vượt quá (404) thì bỏ page và tải lại trang 1', async () => {
    vi.mocked(searchBooks)
      .mockRejectedValueOnce(apiError(404, 'NOT_FOUND', 'Trang không hợp lệ.'))
      .mockResolvedValue(response())
    const { router } = renderApp('/search?q=abc&page=9')

    await waitFor(() => expect(router.state.location.search).toBe('?q=abc'))
    expect(await screen.findByRole('link', { name: /Tâm Lý Học Đám Đông/ })).toBeInTheDocument()
    expect(lastSearchCall()).toEqual({ q: 'abc', category: undefined, page: 1 })
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})

describe('phiên đăng nhập và bộ nhớ đệm gợi ý ô rỗng', () => {
  it('chờ khôi phục phiên xong mới gọi API tìm kiếm', async () => {
    let resolveRefresh: (token: string) => void = () => {}
    vi.mocked(refreshSession).mockReturnValue(
      new Promise((resolve) => {
        resolveRefresh = resolve
      }),
    )
    vi.mocked(getMe).mockResolvedValue(makeUser('customer'))
    renderApp('/search?q=abc')

    await waitFor(() => expect(refreshSession).toHaveBeenCalled())
    expect(searchBooks).not.toHaveBeenCalled()

    resolveRefresh('token')
    await waitFor(() => expect(searchBooks).toHaveBeenCalledTimes(1))
    expect(getMe).toHaveBeenCalled()
  })

  // jsdom không áp dụng CSS nên có cả hai ô (máy tính, điện thoại): dùng ô đầu tiên
  function searchBox() {
    return screen.getAllByRole('combobox', { name: 'Tìm sách' })[0]
  }

  async function searchFromHome(role: 'customer' | 'guest') {
    const user = userEvent.setup()
    if (role === 'customer') loggedInAsCustomer()
    const { router } = renderApp('/')
    await waitFor(() => expect(refreshSession).toHaveBeenCalled())
    if (role === 'customer') await screen.findByRole('link', { name: 'Sách yêu thích' })

    await user.click(searchBox())
    await screen.findByRole('listbox', { name: 'Gợi ý tìm kiếm' })
    expect(getEmptySearchSuggestions).toHaveBeenCalledTimes(1)

    await user.type(searchBox(), 'abc{Enter}')
    expect(router.state.location.pathname).toBe('/search')
    await screen.findByRole('link', { name: /Tâm Lý Học Đám Đông/ })

    await user.clear(searchBox())
    await screen.findByRole('listbox', { name: 'Gợi ý tìm kiếm' })
  }

  it('khách hàng tìm xong thì gợi ý ô rỗng được tải lại (recent_keywords đã đổi)', async () => {
    await searchFromHome('customer')
    await waitFor(() => expect(getEmptySearchSuggestions).toHaveBeenCalledTimes(2))
  })

  it('khách vãng lai tìm xong vẫn dùng bộ nhớ đệm gợi ý ô rỗng', async () => {
    await searchFromHome('guest')
    expect(getEmptySearchSuggestions).toHaveBeenCalledTimes(1)
  })
})
