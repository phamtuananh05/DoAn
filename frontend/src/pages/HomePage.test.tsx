import { screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { refreshSession } from '../api/auth'
import { getBooks, getCategories } from '../api/catalog'
import { resetBootstrapSession } from '../auth/bootstrap'
import { setGuestPreferences } from '../lib/guestStorage'
import { makeBook, paginated, renderApp } from '../test/utils'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')

beforeEach(() => {
  resetBootstrapSession()
  vi.mocked(refreshSession).mockRejectedValue(new Error('401'))
  setGuestPreferences({ category_ids: [], answered: true })
  vi.mocked(getCategories).mockResolvedValue([{ id: 1, name: 'Văn học', slug: 'van-hoc' }])
})

describe('trang chủ', () => {
  it('hiện 10 sách mới nhất và lối tắt thể loại', async () => {
    vi.mocked(getBooks).mockResolvedValue(paginated([makeBook()]))
    renderApp('/')

    const card = await screen.findByRole('link', { name: /Đắc Nhân Tâm/ })
    expect(card).toHaveAttribute('href', '/books/dac-nhan-tam')
    expect(card).toHaveTextContent('86.000đ')
    expect(getBooks).toHaveBeenCalledWith({ ordering: '-created_at', page_size: 10 })
    expect(screen.getByRole('link', { name: 'Văn học' })).toHaveAttribute('href', '/books?category=van-hoc')
  })

  it('chưa có sách thì hiện trạng thái rỗng', async () => {
    vi.mocked(getBooks).mockResolvedValue(paginated([]))
    renderApp('/')

    expect(await screen.findByRole('heading', { name: 'Chưa có sách' })).toBeInTheDocument()
  })
})
