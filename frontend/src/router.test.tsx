import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getMe, login, refreshSession } from './api/auth'
import { resetBootstrapSession } from './auth/bootstrap'
import { RequireAuth } from './components/RequireAuth'
import { RootLayout } from './components/RootLayout'
import { apiError, makeUser, renderApp } from './test/utils'
import type { Role } from './types/auth'
// Nạp sẵn trang tải riêng (React.lazy): lần biên dịch đầu có thể lâu hơn thời gian chờ của findBy
import './admin/AdminHomePage'

vi.mock('./api/auth')
vi.mock('./api/cart')
vi.mock('./api/catalog')
vi.mock('./api/recommendations')
// Bảng điều khiển ở /admin gọi API thống kê
vi.mock('./api/admin/stats')

beforeEach(() => {
  resetBootstrapSession()
})

function loggedInAs(role: Role) {
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser(role))
}

function guest() {
  vi.mocked(refreshSession).mockRejectedValue(new Error('401'))
}

describe('phân quyền khu quản trị', () => {
  it('khách vãng lai vào /admin thì chuyển tới đăng nhập kèm next', async () => {
    guest()
    const { router } = renderApp('/admin')

    expect(await screen.findByRole('heading', { name: 'Đăng nhập' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/login')
    expect(router.state.location.search).toBe('?next=%2Fadmin')
  })

  it('khách hàng vào /admin thì thấy không có quyền', async () => {
    loggedInAs('customer')
    renderApp('/admin')

    expect(await screen.findByRole('heading', { name: 'Không có quyền truy cập' })).toBeInTheDocument()
  })

  it('quản trị viên vào được /admin', async () => {
    loggedInAs('admin')
    renderApp('/admin')

    expect(await screen.findByRole('heading', { name: 'Tổng quan' })).toBeInTheDocument()
  })

  it('đang khôi phục phiên thì chờ, không chuyển hướng', async () => {
    vi.mocked(refreshSession).mockReturnValue(new Promise(() => {}))
    const { router } = renderApp('/admin')

    expect(await screen.findByRole('status')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/admin')
  })
})

describe('RequireAuth', () => {
  const routes = [
    {
      element: <RootLayout />,
      children: [
        { element: <RequireAuth />, children: [{ path: 'cart', element: <h1>Giỏ hàng</h1> }] },
        { path: 'login', element: <h1>Trang đăng nhập</h1> },
      ],
    },
  ]

  it('chưa đăng nhập thì chuyển tới đăng nhập kèm next', async () => {
    guest()
    const { router } = renderApp('/cart?page=2', { routes })

    expect(await screen.findByRole('heading', { name: 'Trang đăng nhập' })).toBeInTheDocument()
    expect(router.state.location.search).toBe(`?next=${encodeURIComponent('/cart?page=2')}`)
  })

  it('đã đăng nhập thì vào được', async () => {
    loggedInAs('customer')
    renderApp('/cart', { routes })

    expect(await screen.findByRole('heading', { name: 'Giỏ hàng' })).toBeInTheDocument()
  })
})

it('đường dẫn không tồn tại hiện trang 404', async () => {
  guest()
  renderApp('/khong-ton-tai')

  expect(await screen.findByRole('heading', { name: 'Không tìm thấy trang' })).toBeInTheDocument()
})

describe('trang đăng nhập', () => {
  async function submitLogin() {
    const user = userEvent.setup()
    await user.type(await screen.findByLabelText('Email'), 'a@example.com')
    await user.type(screen.getByLabelText('Mật khẩu'), 'matkhau123')
    await user.click(screen.getByRole('button', { name: 'Đăng nhập' }))
  }

  function loginSucceedsAs(role: Role) {
    vi.mocked(login).mockResolvedValue({ access: 'token', user: makeUser(role) })
  }

  it('chuyển tới next hợp lệ sau khi đăng nhập', async () => {
    guest()
    loginSucceedsAs('admin')
    const { router } = renderApp('/admin')

    await submitLogin()

    expect(await screen.findByRole('heading', { name: 'Tổng quan' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/admin')
  })

  it.each([
    ['admin', '/admin'],
    ['customer', '/'],
  ] as const)('next ra ngoài trang web bị bỏ qua, %s về %s', async (role, home) => {
    guest()
    loginSucceedsAs(role)
    const { router } = renderApp('/login?next=//evil.example.com')

    await submitLogin()

    await waitFor(() => expect(router.state.location.pathname).toBe(home))
  })

  it('đã đăng nhập mà vào /login thì chuyển đi', async () => {
    loggedInAs('customer')
    const { router } = renderApp('/login')

    expect(await screen.findByText('Xin chào, Nguyễn An.')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/')
  })

  it('hiển thị thông báo lỗi của API', async () => {
    guest()
    vi.mocked(login).mockRejectedValue(apiError(401, 'INVALID_CREDENTIALS', 'Email hoặc mật khẩu không đúng.'))
    renderApp('/login')

    await submitLogin()

    expect(await screen.findByRole('alert')).toHaveTextContent('Email hoặc mật khẩu không đúng.')
    expect(screen.getByRole('button', { name: 'Đăng nhập' })).toBeEnabled()
  })

  it('429 hiển thị số giây cần chờ', async () => {
    guest()
    vi.mocked(login).mockRejectedValue(apiError(429, 'TOO_MANY_REQUESTS', 'x', { retry_after: 42 }))
    renderApp('/login')

    await submitLogin()

    expect(await screen.findByRole('alert')).toHaveTextContent('Vui lòng thử lại sau 42 giây.')
  })

  it('429 không có retry_after thì hiện thông báo chung', async () => {
    guest()
    vi.mocked(login).mockRejectedValue(apiError(429, 'TOO_MANY_REQUESTS', 'x', { retry_after: null }))
    renderApp('/login')

    await submitLogin()

    expect(await screen.findByRole('alert')).toHaveTextContent('Bạn thử quá nhiều lần. Vui lòng thử lại sau.')
  })

  it('nút đăng nhập bị tắt khi đang gửi', async () => {
    guest()
    vi.mocked(login).mockReturnValue(new Promise(() => {}))
    renderApp('/login')

    await submitLogin()

    expect(screen.getByRole('button', { name: 'Đang đăng nhập…' })).toBeDisabled()
    expect(login).toHaveBeenCalledTimes(1)
  })
})
