import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  changePassword,
  getMe,
  getPreferredCategories,
  putPreferredCategories,
  refreshSession,
  updateMe,
} from '../api/auth'
import { getCart } from '../api/cart'
import { getCategories } from '../api/catalog'
import { resetBootstrapSession } from '../auth/bootstrap'
import { setGuestPreferences } from '../lib/guestStorage'
import { apiError, makeUser, renderApp } from '../test/utils'
import type { Role } from '../types/auth'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')

const CATEGORIES = [
  { id: 1, name: 'Kỹ năng sống', slug: 'ky-nang-song' },
  { id: 2, name: 'Tiểu thuyết', slug: 'tieu-thuyet' },
  { id: 3, name: 'Thiếu nhi', slug: 'thieu-nhi' },
]

beforeEach(() => {
  resetBootstrapSession()
  setGuestPreferences({ category_ids: [], answered: true })
  vi.mocked(getCart).mockResolvedValue({ items: [], subtotal: 0 })
  vi.mocked(getCategories).mockResolvedValue(CATEGORIES)
})

function loggedInAs(role: Role = 'customer') {
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser(role, { phone: '0912345678', address: '12 Trần Phú' }))
}

async function openAccount(path = '/account') {
  const result = renderApp(path)
  await screen.findByRole('heading', { level: 1, name: 'Tài khoản' })
  return result
}

describe('thông tin cá nhân', () => {
  it('điền sẵn; lưu gửi dữ liệu đã cắt khoảng trắng, tên ở header đổi ngay', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(updateMe).mockImplementation((payload) =>
      Promise.resolve(makeUser('customer', { full_name: payload.full_name, phone: payload.phone, address: payload.address })),
    )
    await openAccount()

    const name = screen.getByLabelText('Họ tên')
    expect(name).toHaveValue('Nguyễn An')
    expect(screen.getByLabelText('Số điện thoại')).toHaveValue('0912345678')
    expect(screen.getByLabelText('Email')).toBeDisabled()

    await user.clear(name)
    await user.type(name, '  Trần Bình  ')
    await user.click(screen.getByRole('button', { name: 'Lưu thông tin' }))

    expect(updateMe).toHaveBeenCalledWith({ full_name: 'Trần Bình', phone: '0912345678', address: '12 Trần Phú' })
    expect(await screen.findByText('Đã lưu thông tin cá nhân.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Tài khoản Trần Bình' })).toBeInTheDocument()
  })

  it('số điện thoại sai thì không gửi; được để trống', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(updateMe).mockResolvedValue(makeUser('customer', { phone: '' }))
    await openAccount()

    const phone = screen.getByLabelText('Số điện thoại')
    await user.clear(phone)
    await user.type(phone, '12345')
    await user.click(screen.getByRole('button', { name: 'Lưu thông tin' }))
    expect(await screen.findByText('Số điện thoại gồm 10 chữ số, bắt đầu bằng 0.')).toBeInTheDocument()
    expect(phone).toHaveAttribute('aria-invalid', 'true')
    expect(updateMe).not.toHaveBeenCalled()

    await user.clear(phone)
    await user.click(screen.getByRole('button', { name: 'Lưu thông tin' }))
    expect(updateMe).toHaveBeenCalledWith(expect.objectContaining({ phone: '' }))
  })

  it('lỗi kiểm tra từ server hiện dưới từng ô', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(updateMe).mockRejectedValue(
      apiError(400, 'VALIDATION_ERROR', 'Dữ liệu không hợp lệ', { full_name: ['Họ tên không hợp lệ.'] }),
    )
    await openAccount()

    await user.click(screen.getByRole('button', { name: 'Lưu thông tin' }))
    expect(await screen.findByText('Họ tên không hợp lệ.')).toBeInTheDocument()
    expect(screen.getByLabelText('Họ tên')).toHaveAttribute('aria-invalid', 'true')
  })
})

describe('đổi mật khẩu', () => {
  async function fill(user: ReturnType<typeof userEvent.setup>, oldPw: string, newPw: string, confirm = newPw) {
    await user.type(screen.getByLabelText('Mật khẩu hiện tại'), oldPw)
    await user.type(screen.getByLabelText('Mật khẩu mới'), newPw)
    await user.type(screen.getByLabelText('Nhập lại mật khẩu mới'), confirm)
    await user.click(screen.getByRole('button', { name: 'Đổi mật khẩu' }))
  }

  it('thành công: gửi đúng dữ liệu, xóa form, báo thành công', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(changePassword).mockResolvedValue()
    await openAccount('/account?tab=password')

    await fill(user, 'matkhau-cu1', 'matkhau-moi2')

    expect(changePassword).toHaveBeenCalledWith({ old_password: 'matkhau-cu1', new_password: 'matkhau-moi2' })
    expect(await screen.findByText(/Đã đổi mật khẩu/)).toBeInTheDocument()
    expect(screen.getByLabelText('Mật khẩu hiện tại')).toHaveValue('')
    expect(screen.getByLabelText('Mật khẩu mới')).toHaveValue('')
    expect(screen.getByLabelText('Nhập lại mật khẩu mới')).toHaveValue('')
  })

  it('WRONG_PASSWORD hiện ở ô mật khẩu hiện tại', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(changePassword).mockRejectedValue(apiError(400, 'WRONG_PASSWORD', 'Mật khẩu hiện tại không đúng.'))
    await openAccount('/account?tab=password')

    await fill(user, 'sai-mat-khau', 'matkhau-moi2')

    expect(await screen.findByText('Mật khẩu hiện tại không đúng.')).toBeInTheDocument()
    expect(screen.getByLabelText('Mật khẩu hiện tại')).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByLabelText('Mật khẩu mới')).toHaveValue('matkhau-moi2')
  })

  it('nhập lại không khớp hoặc mật khẩu toàn số thì không gửi', async () => {
    const user = userEvent.setup()
    loggedInAs()
    await openAccount('/account?tab=password')

    await fill(user, 'matkhau-cu1', 'matkhau-moi2', 'khac-nhau-3')
    expect(await screen.findByText('Mật khẩu nhập lại không khớp.')).toBeInTheDocument()

    await user.clear(screen.getByLabelText('Mật khẩu mới'))
    await user.type(screen.getByLabelText('Mật khẩu mới'), '12345678')
    await user.click(screen.getByRole('button', { name: 'Đổi mật khẩu' }))
    expect(await screen.findByText('Mật khẩu không được chỉ gồm chữ số.')).toBeInTheDocument()
    expect(changePassword).not.toHaveBeenCalled()
  })
})

describe('thể loại quan tâm', () => {
  it('đánh dấu thể loại đã chọn; lưu gửi PUT đúng id', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(getPreferredCategories).mockResolvedValue([CATEGORIES[0]])
    vi.mocked(putPreferredCategories).mockResolvedValue([CATEGORIES[0], CATEGORIES[2]])
    await openAccount('/account?tab=categories')

    const list = await screen.findByRole('list', { name: 'Thể loại' })
    expect(within(list).getByRole('button', { name: /Kỹ năng sống/ })).toHaveAttribute('aria-pressed', 'true')
    expect(within(list).getByRole('button', { name: 'Thiếu nhi' })).toHaveAttribute('aria-pressed', 'false')

    await user.click(within(list).getByRole('button', { name: 'Thiếu nhi' }))
    await user.click(screen.getByRole('button', { name: 'Lưu thể loại' }))

    expect(putPreferredCategories).toHaveBeenCalledWith([1, 3])
    expect(await screen.findByText('Đã lưu thể loại quan tâm.')).toBeInTheDocument()
  })

  it('chưa chọn thể loại nào thì hiện gợi ý chọn', async () => {
    loggedInAs()
    vi.mocked(getPreferredCategories).mockResolvedValue([])
    await openAccount('/account?tab=categories')

    expect(await screen.findByText(/Bạn chưa chọn thể loại nào/)).toBeInTheDocument()
  })
})

it('chuyển tab bằng liên kết, tab đang chọn có aria-current', async () => {
  const user = userEvent.setup()
  loggedInAs()
  const { router } = await openAccount()

  const nav = screen.getByRole('navigation', { name: 'Mục tài khoản' })
  expect(within(nav).getByRole('link', { name: 'Thông tin' })).toHaveAttribute('aria-current', 'page')
  await user.click(within(nav).getByRole('link', { name: 'Đổi mật khẩu' }))
  expect(router.state.location.search).toBe('?tab=password')
  expect(screen.getByLabelText('Mật khẩu hiện tại')).toBeInTheDocument()
})

it('tài khoản quản trị không có tab thể loại quan tâm, không gọi API thể loại', async () => {
  loggedInAs('admin')
  await openAccount('/account?tab=categories')

  const nav = screen.getByRole('navigation', { name: 'Mục tài khoản' })
  expect(within(nav).queryByRole('link', { name: 'Thể loại quan tâm' })).not.toBeInTheDocument()
  expect(screen.getByLabelText('Họ tên')).toBeInTheDocument()
  expect(getPreferredCategories).not.toHaveBeenCalled()
})

it('khách vãng lai vào /account thì chuyển tới đăng nhập', async () => {
  vi.mocked(refreshSession).mockRejectedValue(new Error('401'))
  const { router } = renderApp('/account')

  expect(await screen.findByRole('heading', { name: /Đăng nhập/ })).toBeInTheDocument()
  expect(router.state.location.search).toBe('?next=%2Faccount')
})
