import { screen, waitFor } from '@testing-library/react'
import userEvent, { type UserEvent } from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getPreferredCategories, login, refreshSession, register } from '../api/auth'
import { mergeCart } from '../api/cart'
import { getCategories } from '../api/catalog'
import { resetBootstrapSession } from '../auth/bootstrap'
import { addGuestCartItem, getGuestCart, setGuestPreferences } from '../lib/guestStorage'
import { apiError, makeUser, renderApp } from '../test/utils'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')

const NEW_USER = makeUser('customer', { id: 7, email: 'moi@example.com', full_name: 'Trần Bình' })

beforeEach(() => {
  resetBootstrapSession()
  vi.mocked(refreshSession).mockRejectedValue(new Error('401'))
  vi.mocked(getCategories).mockResolvedValue([
    { id: 1, name: 'Văn học', slug: 'van-hoc' },
    { id: 2, name: 'Kỹ năng sống', slug: 'ky-nang-song' },
  ])
  vi.mocked(register).mockResolvedValue(NEW_USER)
  vi.mocked(login).mockResolvedValue({ access: 'token', user: NEW_USER })
  vi.mocked(mergeCart).mockResolvedValue({ items: [], subtotal: 0 })
  // Tài khoản vừa đăng ký đã có thể loại (chuyển lúc đăng ký) nên luồng sau đăng nhập không PUT
  vi.mocked(getPreferredCategories).mockResolvedValue([{ id: 1, name: 'Văn học', slug: 'van-hoc' }])
})

async function fillForm(user: UserEvent, overrides: Partial<Record<string, string>> = {}) {
  const values = {
    'Họ tên': 'Trần Bình',
    Email: 'moi@example.com',
    'Mật khẩu': 'matkhau123',
    'Nhập lại mật khẩu': 'matkhau123',
    ...overrides,
  }
  for (const [label, value] of Object.entries(values)) {
    if (value) await user.type(await screen.findByLabelText(label), value)
  }
}

describe('trang đăng ký', () => {
  it('gửi thể loại quan tâm hợp lệ, tự đăng nhập, gộp giỏ rồi về `next`', async () => {
    const user = userEvent.setup()
    // id 99 không còn tồn tại: phải bị lọc, nếu không API trả 400
    setGuestPreferences({ category_ids: [1, 99], answered: true })
    addGuestCartItem(5, 2, 10)
    const { router } = renderApp('/register?next=%2Forders')

    await fillForm(user)
    await user.click(screen.getByRole('button', { name: 'Đăng ký' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/orders'))
    expect(register).toHaveBeenCalledWith({
      email: 'moi@example.com',
      password: 'matkhau123',
      full_name: 'Trần Bình',
      preferred_category_ids: [1],
    })
    expect(login).toHaveBeenCalledWith({ email: 'moi@example.com', password: 'matkhau123' })
    expect(mergeCart).toHaveBeenCalledWith([{ book_id: 5, quantity: 2 }])
    expect(getGuestCart()).toEqual([])
  })

  it('không có thể loại quan tâm thì không gửi preferred_category_ids', async () => {
    const user = userEvent.setup()
    setGuestPreferences({ category_ids: [], answered: true })
    renderApp('/register')

    await fillForm(user)
    await user.click(screen.getByRole('button', { name: 'Đăng ký' }))

    await waitFor(() => expect(register).toHaveBeenCalled())
    expect(vi.mocked(register).mock.calls[0][0]).not.toHaveProperty('preferred_category_ids')
  })

  it('email đã tồn tại thì báo ở ô email, không đăng nhập', async () => {
    const user = userEvent.setup()
    setGuestPreferences({ category_ids: [], answered: true })
    vi.mocked(register).mockRejectedValue(apiError(400, 'EMAIL_EXISTS', 'Email đã được sử dụng.'))
    renderApp('/register')

    await fillForm(user)
    await user.click(screen.getByRole('button', { name: 'Đăng ký' }))

    expect(await screen.findByText('Email đã được sử dụng.')).toBeInTheDocument()
    expect(screen.getByLabelText('Email')).toHaveAttribute('aria-invalid', 'true')
    expect(login).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: 'Đăng ký' })).toBeEnabled()
  })

  it('lỗi kiểm tra dữ liệu từ server hiển thị theo từng trường', async () => {
    const user = userEvent.setup()
    setGuestPreferences({ category_ids: [], answered: true })
    vi.mocked(register).mockRejectedValue(
      apiError(400, 'VALIDATION_ERROR', 'Dữ liệu không hợp lệ.', { password: ['Mật khẩu quá phổ biến.'] }),
    )
    renderApp('/register')

    await fillForm(user)
    await user.click(screen.getByRole('button', { name: 'Đăng ký' }))

    expect(await screen.findByText('Mật khẩu quá phổ biến.')).toBeInTheDocument()
  })

  it('429 thì hiện thông báo chờ theo retry_after', async () => {
    const user = userEvent.setup()
    setGuestPreferences({ category_ids: [], answered: true })
    vi.mocked(register).mockRejectedValue(
      apiError(429, 'TOO_MANY_REQUESTS', 'Quá nhiều yêu cầu.', { retry_after: 42 }),
    )
    renderApp('/register')

    await fillForm(user)
    await user.click(screen.getByRole('button', { name: 'Đăng ký' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Vui lòng thử lại sau 42 giây.')
  })

  it('kiểm tra phía trình duyệt: mật khẩu nhập lại không khớp, mật khẩu toàn số thì không gửi', async () => {
    const user = userEvent.setup()
    setGuestPreferences({ category_ids: [], answered: true })
    renderApp('/register')

    await fillForm(user, { 'Mật khẩu': '12345678', 'Nhập lại mật khẩu': '12345679' })
    await user.click(screen.getByRole('button', { name: 'Đăng ký' }))

    expect(await screen.findByText('Mật khẩu không được chỉ gồm chữ số.')).toBeInTheDocument()
    expect(screen.getByText('Mật khẩu nhập lại không khớp.')).toBeInTheDocument()
    expect(register).not.toHaveBeenCalled()
  })

  it('đăng ký xong nhưng tự đăng nhập lỗi thì về trang đăng nhập, điền sẵn email', async () => {
    const user = userEvent.setup()
    setGuestPreferences({ category_ids: [], answered: true })
    vi.mocked(login).mockRejectedValue(new Error('mạng lỗi'))
    const { router } = renderApp('/register?next=%2Forders')

    await fillForm(user)
    await user.click(screen.getByRole('button', { name: 'Đăng ký' }))

    expect(await screen.findByText('Đăng ký thành công. Vui lòng đăng nhập để tiếp tục.')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/login')
    expect(router.state.location.search).toBe('?next=%2Forders')
    expect(screen.getByLabelText('Email')).toHaveValue('moi@example.com')
  })

  it('nút Đăng ký tắt khi đang gửi, bấm nhiều lần chỉ gửi một request', async () => {
    const user = userEvent.setup()
    setGuestPreferences({ category_ids: [], answered: true })
    let resolveRegister: (u: typeof NEW_USER) => void = () => {}
    vi.mocked(register).mockReturnValue(new Promise((resolve) => (resolveRegister = resolve)))
    renderApp('/register')

    await fillForm(user)
    await user.click(screen.getByRole('button', { name: 'Đăng ký' }))
    const button = await screen.findByRole('button', { name: 'Đang tạo tài khoản…' })
    expect(button).toBeDisabled()
    await user.click(button)

    resolveRegister(NEW_USER)
    await waitFor(() => expect(login).toHaveBeenCalledTimes(1))
    expect(register).toHaveBeenCalledTimes(1)
  })
})
