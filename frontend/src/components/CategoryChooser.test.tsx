import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getMe, refreshSession } from '../api/auth'
import { getCategories } from '../api/catalog'
import { getGuestPreferences, setGuestPreferences, STORAGE_KEYS } from '../lib/guestStorage'
import { resetBootstrapSession } from '../auth/bootstrap'
import { makeUser, renderApp } from '../test/utils'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/recommendations')

const CATEGORIES = [
  { id: 1, name: 'Văn học', slug: 'van-hoc' },
  { id: 2, name: 'Kỹ năng sống', slug: 'ky-nang-song' },
  { id: 3, name: 'Thiếu nhi', slug: 'thieu-nhi' },
]

beforeEach(() => {
  resetBootstrapSession()
  vi.mocked(refreshSession).mockRejectedValue(new Error('401'))
  vi.mocked(getCategories).mockResolvedValue(CATEGORIES)
})

describe('hộp chọn thể loại quan tâm', () => {
  it('khách vãng lai lần đầu thấy hộp chọn; lưu thì ghi localStorage và đóng', async () => {
    const user = userEvent.setup()
    renderApp('/')

    const dialog = await screen.findByRole('dialog', { name: 'Bạn thích đọc thể loại nào?' })
    expect(dialog).toBeInTheDocument()
    // Chưa chọn thì không lưu được
    expect(screen.getByRole('button', { name: 'Lưu' })).toBeDisabled()

    await user.click(screen.getByRole('button', { name: 'Văn học' }))
    await user.click(screen.getByRole('button', { name: 'Thiếu nhi' }))
    expect(screen.getByRole('button', { name: 'Văn học' })).toHaveAttribute('aria-pressed', 'true')
    await user.click(screen.getByRole('button', { name: 'Lưu (2)' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(getGuestPreferences()).toEqual({ category_ids: [1, 3], answered: true })
  })

  it('bấm "Bỏ qua" thì đánh dấu đã trả lời, không lưu thể loại', async () => {
    const user = userEvent.setup()
    renderApp('/')

    await screen.findByRole('dialog')
    await user.click(screen.getByRole('button', { name: 'Bỏ qua' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(getGuestPreferences()).toEqual({ category_ids: [], answered: true })
  })

  it('phím Esc tính như "Bỏ qua"', async () => {
    const user = userEvent.setup()
    renderApp('/')

    await screen.findByRole('dialog')
    await user.keyboard('{Escape}')

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(getGuestPreferences().answered).toBe(true)
  })

  it('đã trả lời thì lần truy cập sau không hiện lại, không tải thể loại', async () => {
    const user = userEvent.setup()
    const first = renderApp('/')
    await screen.findByRole('dialog')
    await user.click(screen.getByRole('button', { name: 'Bỏ qua' }))
    first.unmount()
    vi.mocked(getCategories).mockClear()

    // Tải lại trang. Dùng trang không tự tải thể loại (trang chủ có lối tắt thể loại)
    // để chỉ kiểm tra hộp chọn.
    resetBootstrapSession()
    renderApp('/khong-ton-tai')

    expect(await screen.findByRole('link', { name: 'Đăng nhập' })).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(getCategories).not.toHaveBeenCalled()
  })

  it('khách hàng đã đăng nhập không thấy hộp chọn', async () => {
    vi.mocked(refreshSession).mockResolvedValue('token')
    vi.mocked(getMe).mockResolvedValue(makeUser('customer'))
    // Trang không tự tải thể loại, để chỉ kiểm tra hộp chọn
    renderApp('/khong-ton-tai')

    expect(await screen.findByRole('button', { name: /^Tài khoản/ })).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(getCategories).not.toHaveBeenCalled()
  })

  it('không hiện ở trang đăng nhập và đăng ký', async () => {
    renderApp('/login')
    expect(await screen.findByRole('heading', { name: 'Đăng nhập' })).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(getCategories).not.toHaveBeenCalled()
  })

  it('tải thể loại lỗi thì không chặn trang và lần sau vẫn hỏi', async () => {
    vi.mocked(getCategories).mockRejectedValue(new Error('500'))
    renderApp('/')

    await waitFor(() => expect(getCategories).toHaveBeenCalled())
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(localStorage.getItem(STORAGE_KEYS.preferredCategories)).toBeNull()
  })

  it('thể loại đã chọn trước đó vẫn giữ khi trả lời từ tab khác', async () => {
    // Tab khác đã trả lời trước khi trang này dựng: đọc localStorage lúc dựng nên không hỏi
    setGuestPreferences({ category_ids: [2], answered: true })
    renderApp('/')

    expect(await screen.findByRole('link', { name: 'Đăng nhập' })).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(getGuestPreferences().category_ids).toEqual([2])
  })
})
