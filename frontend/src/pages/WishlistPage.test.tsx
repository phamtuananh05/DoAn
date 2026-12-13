import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getMe, refreshSession } from '../api/auth'
import { getCart } from '../api/cart'
import { getWishlist, removeFromWishlist } from '../api/wishlist'
import { resetBootstrapSession } from '../auth/bootstrap'
import { setGuestPreferences } from '../lib/guestStorage'
import { apiError, makeBook, makeUser, paginated, renderApp } from '../test/utils'
import type { Role } from '../types/auth'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/wishlist')

beforeEach(() => {
  resetBootstrapSession()
  setGuestPreferences({ category_ids: [], answered: true })
  vi.mocked(getCart).mockResolvedValue({ items: [], subtotal: 0 })
})

function loggedInAs(role: Role = 'customer') {
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser(role))
}

const SECOND = makeBook({ id: 6, slug: 'nha-gia-kim', title: 'Nhà Giả Kim', price: 79000 })

describe('sách yêu thích', () => {
  it('hiện danh sách; bỏ yêu thích gọi DELETE và xóa sách khỏi danh sách', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(getWishlist).mockResolvedValue(paginated([makeBook(), SECOND]))
    vi.mocked(removeFromWishlist).mockResolvedValue()
    renderApp('/wishlist')

    expect(await screen.findByRole('link', { name: /Nhà Giả Kim/ })).toHaveAttribute('href', '/books/nha-gia-kim')
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Sách yêu thích(2 sách)')

    await user.click(screen.getByRole('button', { name: 'Bỏ yêu thích Nhà Giả Kim' }))

    expect(removeFromWishlist).toHaveBeenCalledWith(6)
    expect(await screen.findByText('Đã bỏ khỏi yêu thích')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Nhà Giả Kim/ })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Đắc Nhân Tâm/ })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Sách yêu thích(1 sách)')
  })

  it('bỏ cuốn cuối cùng thì hiện trạng thái rỗng', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(getWishlist).mockResolvedValue(paginated([makeBook()]))
    vi.mocked(removeFromWishlist).mockResolvedValue()
    renderApp('/wishlist')

    await user.click(await screen.findByRole('button', { name: 'Bỏ yêu thích Đắc Nhân Tâm' }))

    expect(await screen.findByRole('heading', { name: 'Chưa có sách yêu thích' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Xem sách' })).toHaveAttribute('href', '/books')
  })

  it('bỏ yêu thích lỗi thì giữ sách và báo lỗi', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(getWishlist).mockResolvedValue(paginated([makeBook()]))
    vi.mocked(removeFromWishlist).mockRejectedValue(apiError(500, 'INTERNAL_ERROR', 'Lỗi hệ thống'))
    renderApp('/wishlist')

    await user.click(await screen.findByRole('button', { name: 'Bỏ yêu thích Đắc Nhân Tâm' }))

    expect(await screen.findByText('Lỗi hệ thống')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Đắc Nhân Tâm/ })).toBeInTheDocument()
  })

  it('trang 2 bị bỏ hết sách thì về trang 1', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(getWishlist).mockImplementation((page) =>
      Promise.resolve(page === 2 ? paginated([SECOND], 21) : paginated([makeBook()], 20)),
    )
    vi.mocked(removeFromWishlist).mockResolvedValue()
    const { router } = renderApp('/wishlist?page=2')

    await user.click(await screen.findByRole('button', { name: 'Bỏ yêu thích Nhà Giả Kim' }))

    expect(router.state.location.search).toBe('')
    expect(await screen.findByRole('link', { name: /Đắc Nhân Tâm/ })).toBeInTheDocument()
    expect(getWishlist).toHaveBeenLastCalledWith(undefined)
  })

  it('chưa có sách yêu thích', async () => {
    loggedInAs()
    vi.mocked(getWishlist).mockResolvedValue(paginated([]))
    renderApp('/wishlist')

    expect(await screen.findByRole('heading', { name: 'Chưa có sách yêu thích' })).toBeInTheDocument()
  })

  it('menu tài khoản và biểu tượng trên header dẫn tới /wishlist', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(getWishlist).mockResolvedValue(paginated([]))
    renderApp('/wishlist')

    expect(await screen.findByRole('link', { name: 'Sách yêu thích' })).toHaveAttribute('href', '/wishlist')
    await user.click(screen.getByRole('button', { name: 'Tài khoản Nguyễn An' }))
    expect(screen.getByRole('menuitem', { name: 'Sách yêu thích' })).toHaveAttribute('href', '/wishlist')
    expect(screen.getByRole('menuitem', { name: 'Tài khoản' })).toHaveAttribute('href', '/account')
  })
})

it('khách vãng lai vào /wishlist thì chuyển tới đăng nhập (BR10)', async () => {
  vi.mocked(refreshSession).mockRejectedValue(new Error('401'))
  const { router } = renderApp('/wishlist')

  expect(await screen.findByRole('heading', { name: /Đăng nhập/ })).toBeInTheDocument()
  expect(router.state.location.pathname).toBe('/login')
  expect(router.state.location.search).toBe('?next=%2Fwishlist')
  expect(getWishlist).not.toHaveBeenCalled()
})

it('tài khoản quản trị: hiện thông báo, không gọi API yêu thích', async () => {
  loggedInAs('admin')
  renderApp('/wishlist')

  expect(await screen.findByText('Tài khoản quản trị không dùng chức năng mua hàng.')).toBeInTheDocument()
  expect(getWishlist).not.toHaveBeenCalled()
})
