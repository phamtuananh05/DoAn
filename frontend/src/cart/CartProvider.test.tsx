import { screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getMe, refreshSession } from '../api/auth'
import { getCart } from '../api/cart'
import { resetBootstrapSession } from '../auth/bootstrap'
import { addGuestCartItem, setGuestPreferences } from '../lib/guestStorage'
import { makeBook, makeUser, renderApp } from '../test/utils'
import type { Role } from '../types/auth'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')

// Trang không gọi API sách, chỉ để xem huy hiệu giỏ trên header
const PAGE = '/khong-ton-tai'

beforeEach(() => {
  resetBootstrapSession()
  setGuestPreferences({ category_ids: [], answered: true })
})

function loggedInAs(role: Role) {
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser(role))
}

describe('huy hiệu giỏ hàng', () => {
  it('khách vãng lai: đếm số đầu sách trong localStorage', async () => {
    vi.mocked(refreshSession).mockRejectedValue(new Error('401'))
    addGuestCartItem(1, 3, 10)
    addGuestCartItem(2, 1, 10)
    renderApp(PAGE)

    expect(await screen.findByRole('link', { name: 'Giỏ hàng (2 sách)' })).toHaveAttribute('href', '/cart')
    expect(getCart).not.toHaveBeenCalled()
  })

  it('khách hàng: đếm theo giỏ trên server', async () => {
    loggedInAs('customer')
    const line = { book: makeBook(), quantity: 1, line_total: 86000, is_available: true, stock: 3 }
    vi.mocked(getCart).mockResolvedValue({
      items: [line, { ...line, book: makeBook({ id: 6 }) }, { ...line, book: makeBook({ id: 7 }) }],
      subtotal: 258000,
    })
    renderApp(PAGE)

    expect(await screen.findByRole('link', { name: 'Giỏ hàng (3 sách)' })).toBeInTheDocument()
  })

  it('khách hàng: lỗi tải giỏ thì coi như giỏ rỗng, không chặn trang', async () => {
    loggedInAs('customer')
    vi.mocked(getCart).mockRejectedValue(new Error('500'))
    renderApp(PAGE)

    expect(await screen.findByRole('link', { name: 'Giỏ hàng' })).toBeInTheDocument()
  })

  it('tài khoản quản trị: không có giỏ, không gọi API giỏ', async () => {
    loggedInAs('admin')
    renderApp(PAGE)

    expect(await screen.findByRole('button', { name: /^Tài khoản/ })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /^Giỏ hàng/ })).not.toBeInTheDocument()
    expect(getCart).not.toHaveBeenCalled()
  })
})
