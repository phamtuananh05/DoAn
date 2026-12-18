import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getMe, refreshSession } from '../api/auth'
import { getBooks, getCategories, getPublishers } from '../api/catalog'
import { getHomeRecommendations, getPopularRecommendations } from '../api/recommendations'
import { getEmptySearchSuggestions, getTypingSearchSuggestions } from '../api/search'
import { resetBootstrapSession } from '../auth/bootstrap'
import { SUGGEST_DEBOUNCE_MS } from '../hooks/useSearchSuggestions'
import { addSearchHistory, getSearchHistory, setGuestPreferences } from '../lib/guestStorage'
import { apiError, makeBook, makeUser, paginated, renderApp } from '../test/utils'
import type { Role } from '../types/auth'
import type { SearchEmptySuggestions, SearchTypingSuggestions } from '../types/search'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/recommendations')
vi.mock('../api/search')

const FOR_YOU = makeBook({ id: 40, slug: 'nha-gia-kim', title: 'Nhà Giả Kim' })

function emptySuggestions(overrides: Partial<SearchEmptySuggestions> = {}): SearchEmptySuggestions {
  return {
    recent_keywords: [],
    popular_keywords: ['đắc nhân tâm', 'harry potter'],
    recommended_source: 'popularity',
    recommended_books: [FOR_YOU],
    ...overrides,
  }
}

function typing(overrides: Partial<SearchTypingSuggestions> = {}): SearchTypingSuggestions {
  return { books: [], authors: [], categories: [], ...overrides }
}

beforeEach(() => {
  resetBootstrapSession()
  vi.mocked(refreshSession).mockRejectedValue(new Error('401'))
  setGuestPreferences({ category_ids: [], answered: true })
  vi.mocked(getCategories).mockResolvedValue([])
  vi.mocked(getPublishers).mockResolvedValue([])
  vi.mocked(getBooks).mockResolvedValue(paginated([]))
  vi.mocked(getHomeRecommendations).mockResolvedValue({ source: 'popularity', results: [] })
  vi.mocked(getPopularRecommendations).mockResolvedValue({ source: 'popularity', results: [] })
  vi.mocked(getEmptySearchSuggestions).mockResolvedValue(emptySuggestions())
  vi.mocked(getTypingSearchSuggestions).mockResolvedValue(typing())
})

afterEach(() => {
  vi.useRealTimers()
})

function loggedInAs(role: Role) {
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser(role))
}

// jsdom không áp dụng CSS nên có cả hai ô (máy tính, điện thoại): dùng ô đầu tiên
function searchBox() {
  return screen.getAllByRole('combobox', { name: 'Tìm sách' })[0]
}

function suggestionList() {
  return screen.findByRole('listbox', { name: 'Gợi ý tìm kiếm' })
}

async function openPage(path = '/') {
  const result = renderApp(path)
  // Chờ khôi phục phiên xong (header hiện liên kết theo phiên)
  await screen.findAllByRole('combobox', { name: 'Tìm sách' })
  await waitFor(() => expect(refreshSession).toHaveBeenCalled())
  return result
}

describe('trạng thái 1: ô tìm kiếm rỗng', () => {
  it('focus thì gọi API ngay, hiện từ khóa phổ biến và sách gợi ý kèm mô tả nguồn', async () => {
    const user = userEvent.setup()
    setGuestPreferences({ category_ids: [3, 1], answered: true })
    vi.mocked(getEmptySearchSuggestions).mockResolvedValue(emptySuggestions({ recommended_source: 'preference' }))
    await openPage()

    await user.click(searchBox())

    const list = await suggestionList()
    expect(searchBox()).toHaveAttribute('aria-expanded', 'true')
    expect(within(list).getByRole('group', { name: 'Từ khóa phổ biến' })).toBeInTheDocument()
    expect(within(list).getByRole('option', { name: 'harry potter' })).toBeInTheDocument()
    const forYou = within(list).getByRole('group', { name: 'Gợi ý cho bạn' })
    expect(within(forYou).getByRole('option', { name: 'Nhà Giả Kim' })).toBeInTheDocument()
    expect(within(forYou).getByText('Theo thể loại bạn quan tâm')).toBeInTheDocument()
    // Khách vãng lai gửi thể loại quan tâm (đã sắp xếp)
    expect(getEmptySearchSuggestions).toHaveBeenCalledWith([1, 3])
    expect(getTypingSearchSuggestions).not.toHaveBeenCalled()
  })

  it('khách vãng lai: tìm kiếm gần đây từ trình duyệt (5 mục đầu), "Xóa lịch sử" xóa và ẩn nhóm', async () => {
    const user = userEvent.setup()
    for (const keyword of ['k1', 'k2', 'k3', 'k4', 'k5', 'k6']) addSearchHistory(keyword)
    await openPage()

    await user.click(searchBox())

    const recent = within(await suggestionList()).getByRole('group', { name: 'Tìm kiếm gần đây' })
    expect(within(recent).getAllByRole('option').map((option) => option.textContent)).toEqual([
      'k6',
      'k5',
      'k4',
      'k3',
      'k2',
    ])

    await user.click(screen.getByRole('button', { name: 'Xóa lịch sử' }))
    expect(getSearchHistory()).toEqual([])
    expect(screen.queryByRole('group', { name: 'Tìm kiếm gần đây' })).not.toBeInTheDocument()
    // Hộp vẫn mở với các nhóm còn lại
    expect(screen.getByRole('group', { name: 'Từ khóa phổ biến' })).toBeInTheDocument()
  })

  it('khách hàng: từ khóa gần đây lấy từ server, không gửi thể loại của trình duyệt', async () => {
    const user = userEvent.setup()
    setGuestPreferences({ category_ids: [1], answered: true })
    addSearchHistory('của khách vãng lai')
    loggedInAs('customer')
    vi.mocked(getEmptySearchSuggestions).mockResolvedValue(emptySuggestions({ recent_keywords: ['tâm lý học'] }))
    await openPage()

    await user.click(searchBox())

    const recent = within(await suggestionList()).getByRole('group', { name: 'Tìm kiếm gần đây' })
    expect(within(recent).getByRole('option', { name: 'tâm lý học' })).toBeInTheDocument()
    expect(screen.queryByRole('option', { name: 'của khách vãng lai' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Xóa lịch sử' })).not.toBeInTheDocument()
    expect(getEmptySearchSuggestions).toHaveBeenCalledWith(undefined)
  })

  it('quản trị viên: không có nhóm tìm kiếm gần đây', async () => {
    const user = userEvent.setup()
    addSearchHistory('của khách vãng lai')
    loggedInAs('admin')
    await openPage()

    await user.click(searchBox())

    expect(await suggestionList()).toBeInTheDocument()
    expect(screen.queryByRole('group', { name: 'Tìm kiếm gần đây' })).not.toBeInTheDocument()
    expect(getEmptySearchSuggestions).toHaveBeenCalledWith(undefined)
  })
})

describe('trạng thái theo độ dài từ khóa', () => {
  it('1 ký tự: không gọi API, nhắc nhập thêm', async () => {
    const user = userEvent.setup()
    await openPage()

    await user.type(searchBox(), 'd')

    expect(await screen.findByText('Nhập thêm để tìm')).toBeInTheDocument()
    await new Promise((resolve) => setTimeout(resolve, SUGGEST_DEBOUNCE_MS + 50))
    expect(getTypingSearchSuggestions).not.toHaveBeenCalled()
  })

  it('từ 2 ký tự: chờ 300 ms sau lần gõ cuối rồi gọi đúng một lần', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    await openPage()

    await user.type(searchBox(), 'da')
    await act(() => vi.advanceTimersByTimeAsync(SUGGEST_DEBOUNCE_MS - 50))
    expect(getTypingSearchSuggestions).not.toHaveBeenCalled()

    await act(() => vi.advanceTimersByTimeAsync(50))
    expect(getTypingSearchSuggestions).toHaveBeenCalledTimes(1)
    expect(vi.mocked(getTypingSearchSuggestions).mock.calls[0][0]).toBe('da')

    await act(() => vi.advanceTimersByTimeAsync(SUGGEST_DEBOUNCE_MS * 3))
    expect(getTypingSearchSuggestions).toHaveBeenCalledTimes(1)
  })

  it('gõ tiếp thì hủy request trước (AbortController), kết quả cũ về muộn bị bỏ', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    const pending: { signal?: AbortSignal; resolve: (data: SearchTypingSuggestions) => void }[] = []
    vi.mocked(getTypingSearchSuggestions).mockImplementation(
      (_q, signal) => new Promise((resolve) => pending.push({ signal, resolve })),
    )
    await openPage()

    await user.type(searchBox(), 'dac')
    await act(() => vi.advanceTimersByTimeAsync(SUGGEST_DEBOUNCE_MS))
    expect(pending).toHaveLength(1)
    expect(vi.mocked(getTypingSearchSuggestions).mock.calls[0][0]).toBe('dac')

    await user.type(searchBox(), 'h')
    expect(pending[0].signal?.aborted).toBe(true)
    await act(async () => pending[0].resolve(typing({ books: [makeBook({ id: 1, title: 'Sách Cũ' })] })))
    expect(screen.queryByRole('option', { name: 'Sách Cũ' })).not.toBeInTheDocument()

    await act(() => vi.advanceTimersByTimeAsync(SUGGEST_DEBOUNCE_MS))
    expect(pending).toHaveLength(2)
    expect(vi.mocked(getTypingSearchSuggestions).mock.calls[1][0]).toBe('dach')
    await act(async () => pending[1].resolve(typing({ books: [makeBook({ id: 2, title: 'Sách Mới' })] })))
    expect(await screen.findByRole('option', { name: 'Sách Mới' })).toBeInTheDocument()
    expect(screen.queryByRole('option', { name: 'Sách Cũ' })).not.toBeInTheDocument()
  })
})

describe('trạng thái 2: gợi ý khi đang gõ', () => {
  it('hiện sách, tác giả, thể loại với đúng đường dẫn; bấm sách thì tới trang chi tiết', async () => {
    const user = userEvent.setup()
    vi.mocked(getTypingSearchSuggestions).mockResolvedValue(
      typing({
        books: Array.from({ length: 6 }, (_, i) =>
          makeBook({ id: i + 1, slug: `sach-${i + 1}`, title: `Sách ${i + 1}` }),
        ),
        authors: [{ id: 12, name: 'Nguyễn Nhật Ánh' }],
        categories: [{ slug: 'van-hoc', name: 'Văn học' }],
      }),
    )
    const { router } = await openPage()

    await user.type(searchBox(), 'sach')

    const books = await screen.findByRole('group', { name: 'Sách' })
    expect(within(books).getAllByRole('option')).toHaveLength(5)
    expect(screen.getByRole('group', { name: 'Tác giả' })).toHaveTextContent('Nguyễn Nhật Ánh')
    expect(screen.getByRole('group', { name: 'Thể loại' })).toHaveTextContent('Văn học')
    expect(screen.getByRole('option', { name: 'Tìm “sach”' })).toBeInTheDocument()

    await user.click(screen.getByRole('option', { name: 'Nguyễn Nhật Ánh' }))
    expect(router.state.location.pathname + router.state.location.search).toBe('/books?author=12')

    await user.click(searchBox())
    await user.click(await screen.findByRole('option', { name: 'Văn học' }))
    expect(router.state.location.search).toBe('?category=van-hoc')

    await user.click(searchBox())
    await user.click(await screen.findByRole('option', { name: 'Sách 2' }))
    expect(router.state.location.pathname).toBe('/books/sach-2')
    expect(searchBox()).toHaveAttribute('aria-expanded', 'false')
  })

  it('lỗi 429 thì ẩn gợi ý, vẫn tìm được theo từ khóa', async () => {
    const user = userEvent.setup()
    vi.mocked(getTypingSearchSuggestions).mockRejectedValue(
      apiError(429, 'TOO_MANY_REQUESTS', 'Bạn thao tác quá nhanh.', { retry_after: 10 }),
    )
    const { router } = await openPage()

    await user.type(searchBox(), 'harry')
    await waitFor(() => expect(getTypingSearchSuggestions).toHaveBeenCalled())

    const option = await screen.findByRole('option', { name: 'Tìm “harry”' })
    expect(screen.queryByRole('group', { name: 'Sách' })).not.toBeInTheDocument()
    expect(screen.queryByText('Bạn thao tác quá nhanh.')).not.toBeInTheDocument()
    await user.click(option)
    expect(router.state.location.search).toBe('?q=harry')
  })
})

describe('gửi tìm kiếm', () => {
  it('Enter chuyển tới kết quả với từ khóa đã chuẩn hóa; khách vãng lai lưu lịch sử', async () => {
    const user = userEvent.setup()
    const { router } = await openPage()

    await user.type(searchBox(), '  dac   nhan tam {Enter}')

    expect(router.state.location.pathname).toBe('/books')
    expect(router.state.location.search).toBe('?q=dac%20nhan%20tam')
    expect(getSearchHistory()).toEqual(['dac nhan tam'])
    expect(searchBox()).toHaveValue('dac nhan tam')
    expect(searchBox()).toHaveAttribute('aria-expanded', 'false')
  })

  it('khách hàng không ghi lịch sử vào trình duyệt; lần mở sau gọi lại gợi ý ô rỗng', async () => {
    const user = userEvent.setup()
    loggedInAs('customer')
    const { router } = await openPage()

    await user.click(searchBox())
    await suggestionList()
    expect(getEmptySearchSuggestions).toHaveBeenCalledTimes(1)
    await user.type(searchBox(), 'abc{Enter}')
    expect(router.state.location.search).toBe('?q=abc')
    expect(getSearchHistory()).toEqual([])

    await user.clear(searchBox())
    await suggestionList()
    // Khóa gợi ý ô rỗng đã bị xóa (recent_keywords có thể đã đổi): gọi lại server
    await waitFor(() => expect(getEmptySearchSuggestions).toHaveBeenCalledTimes(2))
  })

  it('khách vãng lai mở lại ô rỗng thì dùng bộ nhớ đệm', async () => {
    const user = userEvent.setup()
    await openPage()

    await user.click(searchBox())
    await suggestionList()
    await user.type(searchBox(), 'abc{Enter}')
    await user.clear(searchBox())
    expect(await screen.findByRole('group', { name: 'Tìm kiếm gần đây' })).toHaveTextContent('abc')
    expect(getEmptySearchSuggestions).toHaveBeenCalledTimes(1)
  })

  it('từ khóa NFD và NFC là một: một mục lịch sử, cùng đường dẫn', async () => {
    const user = userEvent.setup()
    const { router } = await openPage()
    const nfd = 'tâm'
    const nfc = 'tâm'

    fireEvent.change(searchBox(), { target: { value: nfd } })
    fireEvent.submit(searchBox().closest('form')!)
    const firstSearch = router.state.location.search

    await user.clear(searchBox())
    fireEvent.change(searchBox(), { target: { value: nfc } })
    fireEvent.submit(searchBox().closest('form')!)

    expect(firstSearch).toBe(`?q=${encodeURIComponent(nfc)}`)
    expect(router.state.location.search).toBe(firstSearch)
    expect(getSearchHistory()).toEqual([nfc])
  })
})

describe('bàn phím và bộ gõ', () => {
  it('↓ ↓ Enter chọn mục thứ hai; Esc đóng hộp', async () => {
    const user = userEvent.setup()
    addSearchHistory('b')
    addSearchHistory('a')
    const { router } = await openPage()

    await user.click(searchBox())
    await suggestionList()
    await user.keyboard('{ArrowDown}{ArrowDown}')
    const active = screen.getByRole('option', { name: 'b' })
    expect(active).toHaveAttribute('aria-selected', 'true')
    expect(searchBox()).toHaveAttribute('aria-activedescendant', active.id)

    await user.keyboard('{Enter}')
    expect(router.state.location.search).toBe('?q=b')

    // Ô hiện từ khóa vừa tìm: xóa đi để về trạng thái 1
    await user.clear(searchBox())
    await suggestionList()
    await user.keyboard('{Escape}')
    expect(searchBox()).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByRole('listbox')).not.toBeInTheDocument()
  })

  it('bộ gõ đang ghép chữ: Enter không chọn gợi ý, không gửi tìm kiếm', async () => {
    const user = userEvent.setup()
    addSearchHistory('a')
    const { router } = await openPage()

    await user.click(searchBox())
    await suggestionList()
    await user.keyboard('{ArrowDown}')
    expect(screen.getByRole('option', { name: 'a' })).toHaveAttribute('aria-selected', 'true')

    fireEvent.keyDown(searchBox(), { key: 'Enter', isComposing: true })
    fireEvent.keyDown(searchBox(), { key: 'Enter', keyCode: 229 })
    fireEvent.compositionStart(searchBox())
    fireEvent.submit(searchBox().closest('form')!)
    expect(router.state.location.pathname).toBe('/')

    fireEvent.compositionEnd(searchBox())
    fireEvent.keyDown(searchBox(), { key: 'Enter' })
    expect(router.state.location.search).toBe('?q=a')
  })

  it('bấm ra ngoài thì đóng hộp gợi ý', async () => {
    const user = userEvent.setup()
    await openPage()

    await user.click(searchBox())
    await suggestionList()
    await user.click(document.body)

    expect(searchBox()).toHaveAttribute('aria-expanded', 'false')
  })
})
