import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getMe, refreshSession } from '../api/auth'
import { getCart, removeCartItem, updateCartItem } from '../api/cart'
import { getBooksByIds } from '../api/catalog'
import { resetBootstrapSession } from '../auth/bootstrap'
import { addGuestCartItem, getGuestCart, setGuestPreferences } from '../lib/guestStorage'
import { apiError, makeBook, makeCartLine, makeUser, renderApp } from '../test/utils'
import type { Role } from '../types/auth'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')

beforeEach(() => {
  resetBootstrapSession()
  setGuestPreferences({ category_ids: [], answered: true })
})

function guest() {
  vi.mocked(refreshSession).mockRejectedValue(new Error('401'))
}

function loggedInAs(role: Role = 'customer') {
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser(role))
}

async function openCart() {
  const result = renderApp('/cart')
  await screen.findByRole('heading', { level: 1, name: /Giỏ hàng/ })
  return result
}

describe('giỏ hàng của khách vãng lai', () => {
  it('bấm "Đặt hàng" thì chuyển tới đăng nhập kèm next=/checkout (BR05)', async () => {
    const user = userEvent.setup()
    guest()
    addGuestCartItem(5, 1, 3)
    vi.mocked(getBooksByIds).mockResolvedValue([makeBook()])
    const { router } = await openCart()

    await user.click(await screen.findByRole('button', { name: 'Đặt hàng' }))

    expect(router.state.location.pathname).toBe('/login')
    expect(router.state.location.search).toBe('?next=%2Fcheckout')
    expect(getCart).not.toHaveBeenCalled()
  })

  it('bỏ sách không còn được API trả về khỏi localStorage và báo cho khách', async () => {
    guest()
    addGuestCartItem(9, 1, 5)
    addGuestCartItem(5, 2, 3)
    vi.mocked(getBooksByIds).mockResolvedValue([makeBook()])
    await openCart()

    expect(await screen.findByText('1 sách không còn bán đã được bỏ khỏi giỏ.')).toBeInTheDocument()
    expect(getBooksByIds).toHaveBeenCalledWith([5, 9])
    expect(getGuestCart()).toEqual([{ book_id: 5, quantity: 2 }])
    // Huy hiệu được đếm lại bất đồng bộ sau khi bỏ sách
    expect(await screen.findByRole('link', { name: 'Giỏ hàng (1 sách)' })).toBeInTheDocument()
  })

  it('lỗi tải sách thì không xóa gì khỏi giỏ', async () => {
    guest()
    addGuestCartItem(5, 2, 3)
    vi.mocked(getBooksByIds).mockRejectedValue(new Error('mạng lỗi'))
    await openCart()

    expect(await screen.findByRole('button', { name: 'Thử lại' })).toBeInTheDocument()
    expect(getGuestCart()).toEqual([{ book_id: 5, quantity: 2 }])
  })

  it('sửa số lượng và xóa sách ghi vào localStorage, cập nhật tạm tính và huy hiệu', async () => {
    const user = userEvent.setup()
    guest()
    addGuestCartItem(6, 1, 5)
    addGuestCartItem(5, 1, 3)
    vi.mocked(getBooksByIds).mockResolvedValue([
      makeBook(),
      makeBook({ id: 6, slug: 'nha-gia-kim', title: 'Nhà Giả Kim', price: 79000, stock: 5 }),
    ])
    await openCart()
    const summary = await screen.findByRole('complementary', { name: 'Tóm tắt giỏ hàng' })
    expect(within(summary).getByText('165.000đ')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Tăng số lượng Đắc Nhân Tâm' }))
    expect(getGuestCart()).toEqual([
      { book_id: 5, quantity: 2 },
      { book_id: 6, quantity: 1 },
    ])
    expect(within(summary).getByText('251.000đ')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Xóa Nhà Giả Kim khỏi giỏ' }))
    expect(getGuestCart()).toEqual([{ book_id: 5, quantity: 2 }])
    expect(screen.queryByText('Nhà Giả Kim')).not.toBeInTheDocument()
    expect(await screen.findByRole('link', { name: 'Giỏ hàng (1 sách)' })).toBeInTheDocument()
  })

  it('giỏ rỗng: hiện "Giỏ hàng trống" và nút xem sách', async () => {
    guest()
    vi.mocked(getBooksByIds).mockResolvedValue([])
    await openCart()

    expect(await screen.findByRole('heading', { name: 'Giỏ hàng trống' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Xem sách' })).toHaveAttribute('href', '/books')
  })
})

describe('giỏ hàng của khách hàng', () => {
  it('sửa số lượng gọi PATCH, xóa gọi DELETE đúng id sách', async () => {
    const user = userEvent.setup()
    loggedInAs()
    const first = makeCartLine({ stock: 5 })
    const second = makeCartLine({ id: 6, slug: 'nha-gia-kim', title: 'Nhà Giả Kim', price: 79000 })
    vi.mocked(getCart).mockResolvedValue({ items: [first, second], subtotal: 165000 })
    const updated = makeCartLine({ stock: 5 }, { quantity: 2 })
    vi.mocked(updateCartItem).mockResolvedValue({ items: [updated, second], subtotal: 251000 })
    vi.mocked(removeCartItem).mockResolvedValue()
    await openCart()

    await user.click(await screen.findByRole('button', { name: 'Tăng số lượng Đắc Nhân Tâm' }))
    expect(updateCartItem).toHaveBeenCalledWith(5, 2)
    expect(await screen.findByText('251.000đ')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Xóa Nhà Giả Kim khỏi giỏ' }))
    expect(removeCartItem).toHaveBeenCalledWith(6)
    expect(screen.queryByText('Nhà Giả Kim')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Đặt hàng' })).toBeEnabled()
  })

  it('sách ngừng bán và sách vượt tồn kho được cảnh báo, nút "Đặt hàng" bị tắt', async () => {
    loggedInAs()
    vi.mocked(getCart).mockResolvedValue({
      items: [
        makeCartLine({ id: 7, slug: 'sach-an', title: 'Sách Ẩn' }, { is_available: false }),
        makeCartLine({ stock: 2 }, { quantity: 4, stock: 2 }),
      ],
      subtotal: 344000,
    })
    await openCart()

    expect(await screen.findByText('Ngừng kinh doanh. Vui lòng xóa sách này khỏi giỏ.')).toBeInTheDocument()
    expect(screen.getByText('Chỉ còn 2 cuốn. Vui lòng giảm số lượng.')).toBeInTheDocument()
    // Sách ngừng bán không có liên kết tới trang chi tiết
    expect(screen.queryByRole('link', { name: 'Sách Ẩn' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Đặt hàng' })).toBeDisabled()
    expect(
      screen.getByText('Xóa sách ngừng kinh doanh hoặc giảm số lượng trước khi đặt hàng.'),
    ).toBeInTheDocument()
  })

  it('giỏ hợp lệ: bấm "Đặt hàng" chuyển tới /checkout', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(getCart).mockResolvedValue({ items: [makeCartLine()], subtotal: 86000 })
    const { router } = await openCart()

    await user.click(await screen.findByRole('button', { name: 'Đặt hàng' }))
    expect(router.state.location.pathname).toBe('/checkout')
  })

  describe('gõ số lượng trực tiếp vào ô', () => {
    async function openWithStock(stock: number) {
      loggedInAs()
      vi.mocked(getCart).mockResolvedValue({ items: [makeCartLine({ stock })], subtotal: 86000 })
      await openCart()
      return screen.findByLabelText('Số lượng Đắc Nhân Tâm')
    }

    it('gõ "10" chỉ gửi khi rời ô, gửi đúng quantity = 10 một lần', async () => {
      const user = userEvent.setup()
      const input = await openWithStock(20)
      vi.mocked(updateCartItem).mockResolvedValue({
        items: [makeCartLine({ stock: 20 }, { quantity: 10 })],
        subtotal: 860000,
      })

      await user.clear(input)
      await user.type(input, '10')
      expect(updateCartItem).not.toHaveBeenCalled()

      await user.tab()
      expect(updateCartItem).toHaveBeenCalledTimes(1)
      expect(updateCartItem).toHaveBeenCalledWith(5, 10)
      expect(await screen.findByText('860.000đ', { selector: 'aside span' })).toBeInTheDocument()
    })

    it('nhấn Enter thì gửi ngay', async () => {
      const user = userEvent.setup()
      const input = await openWithStock(20)
      vi.mocked(updateCartItem).mockResolvedValue({
        items: [makeCartLine({ stock: 20 }, { quantity: 4 })],
        subtotal: 344000,
      })

      await user.clear(input)
      await user.type(input, '4{Enter}')
      expect(updateCartItem).toHaveBeenCalledTimes(1)
      expect(updateCartItem).toHaveBeenCalledWith(5, 4)
    })

    it('xóa trống rồi rời ô thì trả về số cũ, không gửi', async () => {
      const user = userEvent.setup()
      const input = await openWithStock(20)

      await user.clear(input)
      await user.tab()
      expect(input).toHaveValue(1)
      expect(updateCartItem).not.toHaveBeenCalled()
    })

    it('gõ vượt tồn kho thì gửi số tối đa bằng tồn kho', async () => {
      const user = userEvent.setup()
      const input = await openWithStock(5)
      vi.mocked(updateCartItem).mockResolvedValue({
        items: [makeCartLine({ stock: 5 }, { quantity: 5 })],
        subtotal: 430000,
      })

      await user.clear(input)
      await user.type(input, '12')
      await user.tab()
      expect(updateCartItem).toHaveBeenCalledTimes(1)
      expect(updateCartItem).toHaveBeenCalledWith(5, 5)
    })
  })

  it('server báo OUT_OF_STOCK khi sửa số lượng: hiện lỗi và tải lại giỏ', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(getCart).mockResolvedValue({ items: [makeCartLine({ stock: 5 })], subtotal: 86000 })
    vi.mocked(updateCartItem).mockRejectedValue(
      apiError(400, 'OUT_OF_STOCK', 'Không đủ tồn kho', { book_id: 5, available: 1, in_cart: 1 }),
    )
    await openCart()
    const callsBefore = vi.mocked(getCart).mock.calls.length

    await user.click(await screen.findByRole('button', { name: 'Tăng số lượng Đắc Nhân Tâm' }))

    expect(await screen.findByText('Chỉ còn 1 cuốn.')).toBeInTheDocument()
    expect(vi.mocked(getCart).mock.calls.length).toBeGreaterThan(callsBefore)
  })
})

it('tài khoản quản trị: hiện thông báo, không gọi API giỏ', async () => {
  loggedInAs('admin')
  renderApp('/cart')

  expect(await screen.findByText('Tài khoản quản trị không dùng chức năng mua hàng.')).toBeInTheDocument()
  expect(getCart).not.toHaveBeenCalled()
  expect(getBooksByIds).not.toHaveBeenCalled()
})
