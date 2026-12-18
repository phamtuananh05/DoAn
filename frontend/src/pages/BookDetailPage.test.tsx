import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getMe, refreshSession } from '../api/auth'
import { addCartItem, getCart } from '../api/cart'
import { getBook, getBookReviews } from '../api/catalog'
import { getAlsoLikedBooks, getSimilarBooks } from '../api/recommendations'
import { createReview, updateReview } from '../api/reviews'
import { addToWishlist, removeFromWishlist } from '../api/wishlist'
import { resetBootstrapSession } from '../auth/bootstrap'
import { addGuestCartItem, getGuestCart, setGuestPreferences } from '../lib/guestStorage'
import { apiError, makeBook, makeBookDetail, makeUser, paginated, renderApp } from '../test/utils'
import type { Role } from '../types/auth'
import type { BookDetail } from '../types/catalog'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/wishlist')
vi.mock('../api/reviews')
vi.mock('../api/recommendations')

const PATH = '/books/dac-nhan-tam'
const XSS = '<img src=x onerror=alert(1)>'

beforeEach(() => {
  resetBootstrapSession()
  // Khách vãng lai đã trả lời hộp chọn thể loại, để hộp không che trang
  setGuestPreferences({ category_ids: [], answered: true })
  vi.mocked(getBookReviews).mockResolvedValue(paginated([]))
  vi.mocked(getCart).mockResolvedValue({ items: [], subtotal: 0 })
  // Mặc định không có sách gợi ý: hai khối gợi ý ẩn
  vi.mocked(getSimilarBooks).mockResolvedValue({ source: 'cb', results: [] })
  vi.mocked(getAlsoLikedBooks).mockResolvedValue({ source: 'cb', results: [] })
})

function guest() {
  vi.mocked(refreshSession).mockRejectedValue(new Error('401'))
}

function loggedInAs(role: Role = 'customer') {
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser(role))
}

function bookIs(overrides: Partial<BookDetail> = {}) {
  vi.mocked(getBook).mockResolvedValue(makeBookDetail(overrides))
}

async function openPage() {
  const result = renderApp(PATH)
  await screen.findByRole('heading', { level: 1, name: 'Đắc Nhân Tâm' })
  return result
}

describe('tải chi tiết sách', () => {
  it('chờ khôi phục phiên xong mới gọi API chi tiết sách', async () => {
    let finishRefresh: (token: string) => void = () => {}
    vi.mocked(refreshSession).mockReturnValue(new Promise((resolve) => (finishRefresh = resolve)))
    vi.mocked(getMe).mockResolvedValue(makeUser('customer'))
    bookIs()
    renderApp(PATH)

    expect(await screen.findByLabelText('Đang tải sách')).toBeInTheDocument()
    expect(getBook).not.toHaveBeenCalled()

    finishRefresh('token')
    expect(await screen.findByRole('heading', { level: 1, name: 'Đắc Nhân Tâm' })).toBeInTheDocument()
    expect(getBook).toHaveBeenCalledTimes(1)
    expect(getBook).toHaveBeenCalledWith('dac-nhan-tam')
  })

  it('sách không tồn tại hoặc bị ẩn (404) thì hiện trang không tìm thấy', async () => {
    guest()
    vi.mocked(getBook).mockRejectedValue(apiError(404, 'NOT_FOUND'))
    renderApp(PATH)

    expect(await screen.findByRole('heading', { name: 'Không tìm thấy trang' })).toBeInTheDocument()
  })

  it('lỗi khác thì hiện nút thử lại', async () => {
    const user = userEvent.setup()
    guest()
    vi.mocked(getBook).mockRejectedValueOnce(new Error('mạng lỗi'))
    bookIs()
    renderApp(PATH)

    await user.click(await screen.findByRole('button', { name: 'Thử lại' }))
    expect(await screen.findByRole('heading', { level: 1, name: 'Đắc Nhân Tâm' })).toBeInTheDocument()
  })

  it('mô tả và bình luận chứa HTML hiển thị nguyên văn, không tạo thẻ img', async () => {
    guest()
    bookIs({ description: `Mô tả ${XSS}` })
    vi.mocked(getBookReviews).mockResolvedValue(
      paginated([
        { id: 1, user_name: 'Kẻ xấu', rating: 1, comment: XSS, created_at: '2027-01-15T07:30:00Z', updated_at: '2027-01-15T07:30:00Z' },
      ]),
    )
    const { container } = await openPage()

    expect(await screen.findByText(XSS)).toBeInTheDocument()
    expect(screen.getByText(`Mô tả ${XSS}`)).toBeInTheDocument()
    expect(container.querySelector('img')).toBeNull()
    expect(document.querySelector('img')).toBeNull()
  })
})

describe('thêm vào giỏ', () => {
  it('khách vãng lai: ghi localStorage, hiện thông báo, cập nhật huy hiệu giỏ', async () => {
    const user = userEvent.setup()
    guest()
    bookIs({ stock: 3 })
    await openPage()
    expect(screen.getByRole('link', { name: 'Giỏ hàng' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Tăng số lượng' }))
    await user.click(screen.getByRole('button', { name: 'Thêm vào giỏ' }))

    expect(await screen.findByText('Đã thêm vào giỏ hàng')).toBeInTheDocument()
    expect(getGuestCart()).toEqual([{ book_id: 5, quantity: 2 }])
    expect(screen.getByRole('link', { name: 'Giỏ hàng (1 sách)' })).toBeInTheDocument()
    expect(addCartItem).not.toHaveBeenCalled()
  })

  it('khách vãng lai vượt tồn kho: báo số còn lại và số đã có trong giỏ, không ghi thêm', async () => {
    const user = userEvent.setup()
    guest()
    addGuestCartItem(5, 2, 3)
    bookIs({ stock: 3 })
    await openPage()

    await user.click(screen.getByRole('button', { name: 'Tăng số lượng' }))
    await user.click(screen.getByRole('button', { name: 'Thêm vào giỏ' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Chỉ còn 3 cuốn (giỏ đã có 2).')
    expect(getGuestCart()).toEqual([{ book_id: 5, quantity: 2 }])
  })

  it('số lượng không vượt quá tồn kho', async () => {
    const user = userEvent.setup()
    guest()
    bookIs({ stock: 2 })
    await openPage()

    const plus = screen.getByRole('button', { name: 'Tăng số lượng' })
    await user.click(plus)
    expect(screen.getByLabelText('Số lượng')).toHaveValue(2)
    expect(plus).toBeDisabled()
  })

  it('sách hết hàng thì tắt nút thêm giỏ', async () => {
    guest()
    bookIs({ stock: 0 })
    await openPage()

    expect(screen.getAllByText('Hết hàng').length).toBeGreaterThan(0)
    expect(screen.getByRole('button', { name: 'Thêm vào giỏ' })).toBeDisabled()
  })

  it('khách hàng: gọi API giỏ, huy hiệu theo giỏ server trả về', async () => {
    const user = userEvent.setup()
    loggedInAs('customer')
    bookIs()
    const line = { book: makeBook(), quantity: 1, line_total: 86000, is_available: true, stock: 3 }
    vi.mocked(addCartItem).mockResolvedValue({
      items: [line, { ...line, book: makeBook({ id: 6, slug: 'khac' }) }],
      subtotal: 172000,
    })
    await openPage()

    await user.click(screen.getByRole('button', { name: 'Thêm vào giỏ' }))

    expect(addCartItem).toHaveBeenCalledWith(5, 1)
    expect(await screen.findByRole('link', { name: 'Giỏ hàng (2 sách)' })).toBeInTheDocument()
    expect(getGuestCart()).toEqual([])
  })

  it('khách hàng: server báo OUT_OF_STOCK thì hiện số còn lại và số trong giỏ', async () => {
    const user = userEvent.setup()
    loggedInAs('customer')
    bookIs({ stock: 3 })
    vi.mocked(addCartItem).mockRejectedValue(
      apiError(400, 'OUT_OF_STOCK', 'Không đủ tồn kho.', { book_id: 5, available: 2, in_cart: 2 }),
    )
    await openPage()

    await user.click(screen.getByRole('button', { name: 'Thêm vào giỏ' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Chỉ còn 2 cuốn (giỏ đã có 2).')
    // Cập nhật tồn kho theo server
    expect(screen.getByText('Còn 2 cuốn')).toBeInTheDocument()
  })

  it('khách hàng: sách vừa bị ẩn thì báo không còn bán', async () => {
    const user = userEvent.setup()
    loggedInAs('customer')
    bookIs()
    vi.mocked(addCartItem).mockRejectedValue(apiError(400, 'BOOK_UNAVAILABLE'))
    await openPage()

    await user.click(screen.getByRole('button', { name: 'Thêm vào giỏ' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Sách này hiện không còn bán.')
  })

  it('tài khoản quản trị: không có nút mua, không có giỏ trên header', async () => {
    loggedInAs('admin')
    bookIs()
    await openPage()

    expect(screen.getByText('Tài khoản quản trị không dùng chức năng mua hàng.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Thêm vào giỏ' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Yêu thích' })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /^Giỏ hàng/ })).not.toBeInTheDocument()
    expect(getCart).not.toHaveBeenCalled()
  })
})

describe('yêu thích', () => {
  it('khách vãng lai bấm Yêu thích thì tới trang đăng nhập, không gọi API', async () => {
    const user = userEvent.setup()
    guest()
    bookIs()
    const { router } = await openPage()

    await user.click(screen.getByRole('button', { name: 'Yêu thích' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
    expect(router.state.location.search).toBe(`?next=${encodeURIComponent(PATH)}`)
    expect(addToWishlist).not.toHaveBeenCalled()
  })

  it('khách hàng bật rồi tắt yêu thích, giao diện đổi ngay', async () => {
    const user = userEvent.setup()
    loggedInAs('customer')
    bookIs({ is_in_wishlist: false })
    vi.mocked(addToWishlist).mockResolvedValue({ book: makeBook() })
    vi.mocked(removeFromWishlist).mockResolvedValue()
    await openPage()

    await user.click(screen.getByRole('button', { name: 'Yêu thích' }))
    const pressed = await screen.findByRole('button', { name: 'Đã yêu thích' })
    expect(pressed).toHaveAttribute('aria-pressed', 'true')
    expect(addToWishlist).toHaveBeenCalledWith(5)

    await user.click(pressed)
    expect(await screen.findByRole('button', { name: 'Yêu thích' })).toHaveAttribute('aria-pressed', 'false')
    expect(removeFromWishlist).toHaveBeenCalledWith(5)
  })

  it('lỗi khi bật yêu thích thì trả lại trạng thái cũ', async () => {
    const user = userEvent.setup()
    loggedInAs('customer')
    bookIs({ is_in_wishlist: false })
    vi.mocked(addToWishlist).mockRejectedValue(apiError(400, 'BOOK_UNAVAILABLE', 'Sách không còn bán.'))
    await openPage()

    await user.click(screen.getByRole('button', { name: 'Yêu thích' }))

    expect(await screen.findByText('Sách không còn bán.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Yêu thích' })).toHaveAttribute('aria-pressed', 'false')
  })
})

describe('đánh giá', () => {
  describe('liên kết #danh-gia', () => {
    // jsdom chưa có scrollIntoView: gắn tạm hàm giả, ghi lại phần tử được cuộn tới
    let scrolledTo: Element[] = []
    beforeEach(() => {
      scrolledTo = []
      Element.prototype.scrollIntoView = vi.fn(function (this: Element) {
        scrolledTo.push(this)
      })
    })
    afterEach(() => {
      delete (Element.prototype as Partial<Element>).scrollIntoView
    })

    it('URL có #danh-gia: cuộn tới khối đánh giá (id="danh-gia") sau khi sách tải xong', async () => {
      loggedInAs('customer')
      bookIs({ can_review: true })
      renderApp(`${PATH}#danh-gia`)

      const section = await screen.findByRole('region', { name: /^Đánh giá/ })
      expect(section).toHaveAttribute('id', 'danh-gia')
      await waitFor(() => expect(scrolledTo).toEqual([section]))
    })

    it('URL không có #danh-gia: không cuộn', async () => {
      guest()
      bookIs()
      await openPage()

      expect(await screen.findByText('Chưa có đánh giá nào')).toBeInTheDocument()
      expect(scrolledTo).toEqual([])
    })
  })

  it('khách vãng lai thấy danh sách rỗng, không có form', async () => {
    guest()
    bookIs()
    await openPage()

    expect(await screen.findByText('Chưa có đánh giá nào')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Gửi đánh giá' })).not.toBeInTheDocument()
  })

  it('đã mua (can_review) thì gửi được đánh giá, sau đó tải lại sách và danh sách', async () => {
    const user = userEvent.setup()
    loggedInAs('customer')
    bookIs({ can_review: true })
    vi.mocked(createReview).mockResolvedValue({
      id: 9, rating: 4, comment: 'Sách hay', is_visible: true, created_at: '2027-01-15T07:30:00Z', updated_at: '2027-01-15T07:30:00Z',
    })
    await openPage()

    // Chưa chọn sao thì không gửi
    await user.click(screen.getByRole('button', { name: 'Gửi đánh giá' }))
    expect(await screen.findByText('Vui lòng chọn số sao.')).toBeInTheDocument()
    expect(createReview).not.toHaveBeenCalled()

    await user.click(screen.getByLabelText('4 sao'))
    await user.type(screen.getByLabelText('Nhận xét (không bắt buộc)'), '  Sách hay  ')
    await user.click(screen.getByRole('button', { name: 'Gửi đánh giá' }))

    await waitFor(() => expect(createReview).toHaveBeenCalledWith('dac-nhan-tam', { rating: 4, comment: 'Sách hay' }))
    await waitFor(() => expect(getBook).toHaveBeenCalledTimes(2))
    expect(getBookReviews).toHaveBeenCalledTimes(2)
  })

  it('lỗi NOT_PURCHASED hiển thị thông báo của server', async () => {
    const user = userEvent.setup()
    loggedInAs('customer')
    bookIs({ can_review: true })
    vi.mocked(createReview).mockRejectedValue(apiError(400, 'NOT_PURCHASED', 'Bạn chưa mua sách này.'))
    await openPage()

    await user.click(screen.getByLabelText('5 sao'))
    await user.click(screen.getByRole('button', { name: 'Gửi đánh giá' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Bạn chưa mua sách này.')
  })

  it('đánh giá của tôi đang bị ẩn: báo cho khách, vẫn sửa được', async () => {
    const user = userEvent.setup()
    loggedInAs('customer')
    bookIs({
      my_review: {
        id: 7, rating: 5, comment: 'Ý kiến cũ', is_visible: false, created_at: '2027-01-15T07:30:00Z', updated_at: '2027-01-15T07:30:00Z',
      },
    })
    vi.mocked(updateReview).mockResolvedValue({
      id: 7, rating: 2, comment: 'Ý kiến cũ', is_visible: false, created_at: '2027-01-15T07:30:00Z', updated_at: '2027-01-16T07:30:00Z',
    })
    await openPage()

    const box = screen.getByRole('heading', { name: 'Đánh giá của bạn' }).parentElement!.parentElement!
    expect(within(box).getByText(/Đánh giá của bạn đang bị ẩn/)).toBeInTheDocument()
    expect(within(box).getByText('Ý kiến cũ')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Sửa' }))
    expect(screen.getByLabelText('Nhận xét (không bắt buộc)')).toHaveValue('Ý kiến cũ')
    await user.click(screen.getByLabelText('2 sao'))
    await user.click(screen.getByRole('button', { name: 'Lưu đánh giá' }))

    await waitFor(() => expect(updateReview).toHaveBeenCalledWith(7, { rating: 2, comment: 'Ý kiến cũ' }))
    expect(createReview).not.toHaveBeenCalled()
  })
})

describe('gợi ý ở chi tiết sách', () => {
  const SIMILAR = makeBook({ id: 21, slug: 'quang-ganh-lo-di', title: 'Quẳng Gánh Lo Đi' })
  const ALSO_LIKED = makeBook({ id: 22, slug: 'nha-gia-kim', title: 'Nhà Giả Kim' })

  it('sách tải xong thì gọi hai API theo slug, hiện hai khối trước phần đánh giá', async () => {
    guest()
    bookIs()
    vi.mocked(getSimilarBooks).mockResolvedValue({ source: 'cb', results: [SIMILAR] })
    vi.mocked(getAlsoLikedBooks).mockResolvedValue({ source: 'cf', results: [ALSO_LIKED] })
    await openPage()

    const similar = await screen.findByRole('region', { name: 'Sách tương tự' })
    const alsoLiked = await screen.findByRole('region', { name: 'Người đọc sách này cũng thích' })
    expect(getSimilarBooks).toHaveBeenCalledWith('dac-nhan-tam')
    expect(getAlsoLikedBooks).toHaveBeenCalledWith('dac-nhan-tam')
    expect((await within(similar).findByRole('link', { name: /Quẳng Gánh Lo Đi/ }))).toBeInTheDocument()
    expect((await within(alsoLiked).findByRole('link', { name: /Nhà Giả Kim/ }))).toBeInTheDocument()
    expect(within(alsoLiked).getByText('Từ những độc giả có cùng sở thích với bạn')).toBeInTheDocument()
    // "Sách tương tự" không hiện câu mô tả nguồn
    expect(within(similar).queryByText('Dựa trên nội dung những sách bạn quan tâm')).not.toBeInTheDocument()
    // Đứng trước khối đánh giá
    const reviews = screen.getByRole('heading', { level: 2, name: /Đánh giá/ })
    expect(alsoLiked.compareDocumentPosition(reviews) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('"Người đọc sách này cũng thích" không phải CF thì ẩn, "Sách tương tự" vẫn hiện', async () => {
    guest()
    bookIs()
    vi.mocked(getSimilarBooks).mockResolvedValue({ source: 'cb', results: [SIMILAR] })
    vi.mocked(getAlsoLikedBooks).mockResolvedValue({ source: 'cb', results: [ALSO_LIKED] })
    await openPage()

    expect(await screen.findByRole('region', { name: 'Sách tương tự' })).toBeInTheDocument()
    await waitFor(() => expect(getAlsoLikedBooks).toHaveBeenCalled())
    expect(screen.queryByRole('region', { name: 'Người đọc sách này cũng thích' })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Nhà Giả Kim/ })).not.toBeInTheDocument()
  })

  it('"Sách tương tự" dự phòng bằng sách phổ biến thì đổi tiêu đề thành "Sách bán chạy"', async () => {
    guest()
    bookIs()
    vi.mocked(getSimilarBooks).mockResolvedValue({ source: 'popularity', results: [SIMILAR] })
    await openPage()

    expect(await screen.findByRole('region', { name: 'Sách bán chạy' })).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Sách tương tự' })).not.toBeInTheDocument()
  })

  it('sách 404 thì không gọi API gợi ý', async () => {
    guest()
    vi.mocked(getBook).mockRejectedValue(apiError(404, 'NOT_FOUND'))
    renderApp(PATH)

    expect(await screen.findByRole('heading', { name: 'Không tìm thấy trang' })).toBeInTheDocument()
    expect(getSimilarBooks).not.toHaveBeenCalled()
    expect(getAlsoLikedBooks).not.toHaveBeenCalled()
  })

  it('đang chờ chi tiết sách thì chưa gọi API gợi ý', async () => {
    guest()
    let finish: (book: BookDetail) => void = () => {}
    vi.mocked(getBook).mockReturnValue(new Promise((resolve) => (finish = resolve)))
    renderApp(PATH)

    expect(await screen.findByLabelText('Đang tải sách')).toBeInTheDocument()
    expect(getSimilarBooks).not.toHaveBeenCalled()

    finish(makeBookDetail())
    expect(await screen.findByRole('heading', { level: 1, name: 'Đắc Nhân Tâm' })).toBeInTheDocument()
    await waitFor(() => expect(getSimilarBooks).toHaveBeenCalledTimes(1))
  })

  it('khối gợi ý lỗi thì có "Thử lại" trong khối, phần còn lại của trang vẫn dùng được', async () => {
    const user = userEvent.setup()
    guest()
    bookIs()
    vi.mocked(getSimilarBooks)
      .mockRejectedValueOnce(apiError(500, 'INTERNAL_ERROR', 'Lỗi máy chủ'))
      .mockResolvedValue({ source: 'cb', results: [SIMILAR] })
    await openPage()

    const similar = await screen.findByRole('region', { name: 'Sách tương tự' })
    await user.click(await within(similar).findByRole('button', { name: 'Thử lại' }))
    expect(await within(similar).findByRole('link', { name: /Quẳng Gánh Lo Đi/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Thêm vào giỏ' })).toBeEnabled()
    expect(screen.getByRole('heading', { level: 2, name: /Đánh giá/ })).toBeInTheDocument()
  })
})
