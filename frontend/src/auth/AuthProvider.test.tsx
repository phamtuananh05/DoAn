import { act, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getMe, login, logout, refreshSession } from '../api/auth'
import { emitAuthEvent } from '../api/authEvents'
import { mergeCart } from '../api/cart'
import { getAccessToken, setAccessToken } from '../api/tokenStore'
import { addGuestCartItem, getGuestCart } from '../lib/guestStorage'
import { makeUser, renderApp } from '../test/utils'
import { resetBootstrapSession } from './bootstrap'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/recommendations')
// Bảng điều khiển ở /admin gọi API thống kê
vi.mock('../api/admin/stats')

const ACCESS_TOKEN = 'secret-access-token-123'

beforeEach(() => {
  resetBootstrapSession()
  vi.mocked(mergeCart).mockResolvedValue({ items: [], subtotal: 0 })
  vi.mocked(logout).mockResolvedValue()
})

function sessionRestored(user = makeUser('customer')) {
  vi.mocked(refreshSession).mockResolvedValue(ACCESS_TOKEN)
  vi.mocked(getMe).mockResolvedValue(user)
}

function noSession() {
  vi.mocked(refreshSession).mockRejectedValue(new Error('401 NOT_AUTHENTICATED'))
}

describe('khôi phục phiên khi khởi động', () => {
  it('refresh thành công thì gọi /me và thành đã đăng nhập', async () => {
    sessionRestored()
    renderApp('/')

    expect(await screen.findByText('Xin chào, Nguyễn An.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^Tài khoản/ })).toBeInTheDocument()
    expect(getMe).toHaveBeenCalledTimes(1)
  })

  it('refresh lỗi thì là khách vãng lai, không gọi /me, không chuyển trang', async () => {
    noSession()
    const { router } = renderApp('/')

    expect(await screen.findByRole('link', { name: 'Đăng nhập' })).toBeInTheDocument()
    expect(getMe).not.toHaveBeenCalled()
    expect(router.state.location.pathname).toBe('/')
  })

  it('/me lỗi sau khi refresh thì là khách vãng lai', async () => {
    vi.mocked(refreshSession).mockResolvedValue(ACCESS_TOKEN)
    vi.mocked(getMe).mockRejectedValue(new Error('500'))
    renderApp('/')

    expect(await screen.findByRole('link', { name: 'Đăng nhập' })).toBeInTheDocument()
  })

  it('bọc StrictMode vẫn chỉ refresh một lần', async () => {
    sessionRestored()
    renderApp('/', { strict: true })

    expect(await screen.findByText('Xin chào, Nguyễn An.')).toBeInTheDocument()
    expect(refreshSession).toHaveBeenCalledTimes(1)
    expect(getMe).toHaveBeenCalledTimes(1)
  })
})

describe('đăng nhập', () => {
  it('gộp giỏ khách, không có token nào trong localStorage', async () => {
    noSession()
    vi.mocked(login).mockImplementation(async () => {
      setAccessToken(ACCESS_TOKEN)
      return { access: ACCESS_TOKEN, user: makeUser('customer') }
    })
    addGuestCartItem(5, 2, 10)
    const user = userEvent.setup()
    const { router } = renderApp('/login')

    await user.type(await screen.findByLabelText('Email'), 'customer@example.com')
    await user.type(screen.getByLabelText('Mật khẩu'), 'matkhau123')
    await user.click(screen.getByRole('button', { name: 'Đăng nhập' }))

    expect(await screen.findByText('Xin chào, Nguyễn An.')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/')
    expect(login).toHaveBeenCalledWith({ email: 'customer@example.com', password: 'matkhau123' })
    expect(mergeCart).toHaveBeenCalledWith([{ book_id: 5, quantity: 2 }])
    expect(getGuestCart()).toEqual([])
    // Token chỉ nằm trong bộ nhớ; localStorage chỉ có khóa dữ liệu khách vãng lai
    expect(getAccessToken()).toBe(ACCESS_TOKEN)
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i) ?? ''
      expect(key.startsWith('bookstore.')).toBe(true)
      expect(localStorage.getItem(key)).not.toContain(ACCESS_TOKEN)
    }
  })

  it('đăng xuất thì gọi API và về khách vãng lai', async () => {
    sessionRestored()
    const user = userEvent.setup()
    renderApp('/')

    await user.click(await screen.findByRole('button', { name: /^Tài khoản/ }))
    await user.click(screen.getByRole('menuitem', { name: 'Đăng xuất' }))

    expect(await screen.findByRole('link', { name: 'Đăng nhập' })).toBeInTheDocument()
    expect(logout).toHaveBeenCalledTimes(1)
  })

  it('đăng xuất lỗi mạng vẫn về khách vãng lai', async () => {
    sessionRestored()
    vi.mocked(logout).mockRejectedValue(new Error('network'))
    const user = userEvent.setup()
    renderApp('/')

    await user.click(await screen.findByRole('button', { name: /^Tài khoản/ }))
    await user.click(screen.getByRole('menuitem', { name: 'Đăng xuất' }))

    expect(await screen.findByRole('link', { name: 'Đăng nhập' })).toBeInTheDocument()
  })
})

describe('sự kiện từ interceptor', () => {
  it('tài khoản bị khóa: đăng xuất, về trang đăng nhập với thông báo', async () => {
    sessionRestored()
    const { router } = renderApp('/')
    await screen.findByText('Xin chào, Nguyễn An.')

    // Nhiều request bị chặn cùng lúc phát nhiều lần
    act(() => {
      emitAuthEvent('accountLocked')
      emitAuthEvent('accountLocked')
    })

    expect(await screen.findByText('Tài khoản của bạn đã bị khóa.')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/login')
    expect(screen.queryByRole('button', { name: /^Tài khoản/ })).not.toBeInTheDocument()
  })

  it('hết phiên: về trang đăng nhập, giữ đường dẫn để quay lại', async () => {
    sessionRestored(makeUser('admin'))
    const { router } = renderApp('/admin')
    await screen.findByRole('heading', { name: 'Tổng quan' })

    act(() => emitAuthEvent('sessionExpired'))

    expect(await screen.findByText('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/login')
    expect(router.state.location.search).toBe('?next=%2Fadmin')
  })

  it('rời trang đăng nhập thì thông báo không hiện lại', async () => {
    sessionRestored()
    const { router } = renderApp('/')
    await screen.findByText('Xin chào, Nguyễn An.')
    act(() => emitAuthEvent('sessionExpired'))
    await screen.findByText('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.')

    await act(() => router.navigate('/'))
    await act(() => router.navigate('/login'))

    expect(screen.getByRole('heading', { name: 'Đăng nhập' })).toBeInTheDocument()
    expect(screen.queryByText('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.')).not.toBeInTheDocument()
  })

  it('tài khoản bị khóa phát hiện ngay lúc khởi động', async () => {
    vi.mocked(refreshSession).mockImplementation(async () => {
      emitAuthEvent('accountLocked')
      throw new Error('403 ACCOUNT_LOCKED')
    })
    const { router } = renderApp('/')

    expect(await screen.findByText('Tài khoản của bạn đã bị khóa.')).toBeInTheDocument()
    await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
  })
})
