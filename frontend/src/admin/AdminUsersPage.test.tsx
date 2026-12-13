import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getAdminUsers, setAdminUserActive } from '../api/admin/users'
import { getMe, refreshSession } from '../api/auth'
import { resetBootstrapSession } from '../auth/bootstrap'
import { apiError, makeUser, paginated, renderApp } from '../test/utils'
import type { AdminUser } from '../types/admin'
// Nạp sẵn trang tải riêng (React.lazy): lần biên dịch đầu có thể lâu hơn thời gian chờ của findBy
import './AdminUsersPage'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/admin/users')

function makeAdminUser(overrides: Partial<AdminUser> = {}): AdminUser {
  return {
    id: 2,
    email: 'customer@example.com',
    full_name: 'Nguyễn An',
    phone: '0912345678',
    role: 'customer',
    is_active: true,
    date_joined: '2026-03-01T03:00:00Z',
    ...overrides,
  }
}

// Người đang đăng nhập: makeUser('admin') có id = 1
const ME = makeAdminUser({ id: 1, email: 'admin@example.com', full_name: 'Quản Trị', role: 'admin', phone: '' })
const ACTIVE = makeAdminUser()
const LOCKED = makeAdminUser({ id: 3, email: 'locked@example.com', full_name: 'Lê Khóa', is_active: false })

const EMPTY = { search: '', role: '', is_active: '', page: undefined }

beforeEach(() => {
  resetBootstrapSession()
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser('admin'))
  vi.mocked(getAdminUsers).mockResolvedValue(paginated([ME, ACTIVE, LOCKED]))
})

function rowOf(email: string): HTMLElement {
  const row = screen.getByText(email).closest('tr')
  if (!row) throw new Error(`Không có dòng ${email}`)
  return row
}

describe('quản lý người dùng', () => {
  it('hiện thông tin; dòng của chính mình không có nút khóa', async () => {
    renderApp('/admin/users')

    await screen.findByText('customer@example.com')
    expect(getAdminUsers).toHaveBeenCalledWith(EMPTY)
    const me = rowOf('admin@example.com')
    expect(within(me).getByText('Bạn')).toBeInTheDocument()
    expect(within(me).queryByRole('button')).not.toBeInTheDocument()
    expect(within(me).getByText('Quản trị viên')).toBeInTheDocument()

    const active = rowOf('customer@example.com')
    expect(within(active).getByText('Khách hàng')).toBeInTheDocument()
    expect(within(active).getByText('Hoạt động')).toBeInTheDocument()
    expect(within(active).getByText('01/03/2026')).toBeInTheDocument()
    expect(within(active).getByRole('button', { name: 'Khóa customer@example.com' })).toBeInTheDocument()
    expect(within(rowOf('locked@example.com')).getByText('Đã khóa')).toBeInTheDocument()
  })

  it('khóa phải qua hộp xác nhận, gửi is_active=false', async () => {
    const user = userEvent.setup()
    vi.mocked(setAdminUserActive).mockResolvedValue({ ...ACTIVE, is_active: false })
    renderApp('/admin/users')

    await user.click(await screen.findByRole('button', { name: 'Khóa customer@example.com' }))
    const dialog = screen.getByRole('dialog', { name: 'Khóa tài khoản?' })
    expect(dialog).toHaveTextContent('đăng xuất ngay')
    expect(setAdminUserActive).not.toHaveBeenCalled()

    await user.click(within(dialog).getByRole('button', { name: 'Khóa tài khoản' }))

    expect(setAdminUserActive).toHaveBeenCalledWith(2, false)
    expect(await screen.findByText('Đã khóa Nguyễn An')).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(within(rowOf('customer@example.com')).getByText('Đã khóa')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Mở khóa customer@example.com' })).toBeInTheDocument()
  })

  it('"Không khóa" đóng hộp, không gọi API', async () => {
    const user = userEvent.setup()
    renderApp('/admin/users')

    await user.click(await screen.findByRole('button', { name: 'Khóa customer@example.com' }))
    await user.click(screen.getByRole('button', { name: 'Không khóa' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(setAdminUserActive).not.toHaveBeenCalled()
  })

  it('mở khóa bấm trực tiếp, gửi is_active=true', async () => {
    const user = userEvent.setup()
    vi.mocked(setAdminUserActive).mockResolvedValue({ ...LOCKED, is_active: true })
    renderApp('/admin/users')

    await user.click(await screen.findByRole('button', { name: 'Mở khóa locked@example.com' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(setAdminUserActive).toHaveBeenCalledWith(3, true)
    expect(await screen.findByText('Đã mở khóa Lê Khóa')).toBeInTheDocument()
    expect(within(rowOf('locked@example.com')).getByText('Hoạt động')).toBeInTheDocument()
  })

  it('lỗi từ server (CANNOT_LOCK_SELF) hiện message, dòng giữ nguyên', async () => {
    const user = userEvent.setup()
    vi.mocked(setAdminUserActive).mockRejectedValue(
      apiError(400, 'CANNOT_LOCK_SELF', 'Bạn không thể tự khóa tài khoản của mình.'),
    )
    renderApp('/admin/users')

    await user.click(await screen.findByRole('button', { name: 'Khóa customer@example.com' }))
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Khóa tài khoản' }))

    expect(await screen.findByText('Bạn không thể tự khóa tài khoản của mình.')).toBeInTheDocument()
    expect(within(rowOf('customer@example.com')).getByText('Hoạt động')).toBeInTheDocument()
  })

  it('lọc vai trò, trạng thái gửi đúng tham số', async () => {
    const user = userEvent.setup()
    const { router } = renderApp('/admin/users')
    await screen.findByText('customer@example.com')

    await user.selectOptions(screen.getByRole('combobox', { name: 'Vai trò' }), 'admin')
    await waitFor(() => expect(getAdminUsers).toHaveBeenLastCalledWith({ ...EMPTY, role: 'admin' }))
    await user.selectOptions(screen.getByRole('combobox', { name: 'Trạng thái' }), 'false')
    await waitFor(() =>
      expect(getAdminUsers).toHaveBeenLastCalledWith({ ...EMPTY, role: 'admin', is_active: 'false' }),
    )
    expect(router.state.location.search).toBe('?role=admin&is_active=false')
  })
})
