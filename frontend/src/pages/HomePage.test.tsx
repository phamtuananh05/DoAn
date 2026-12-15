import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getMe, refreshSession } from '../api/auth'
import { getCategories } from '../api/catalog'
import { getHomeRecommendations, getPopularRecommendations } from '../api/recommendations'
import { resetBootstrapSession } from '../auth/bootstrap'
import { getGuestPreferences, setGuestPreferences } from '../lib/guestStorage'
import { apiError, makeBook, makeUser, renderApp } from '../test/utils'
import type { PopularType, RecommendationList } from '../types/recommendation'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/recommendations')

const CATEGORIES = [
  { id: 1, name: 'Văn học', slug: 'van-hoc' },
  { id: 2, name: 'Kỹ năng sống', slug: 'ky-nang-song' },
  { id: 3, name: 'Thiếu nhi', slug: 'thieu-nhi' },
]

const HOME_BOOK = makeBook({ id: 1, slug: 'nha-gia-kim', title: 'Nhà Giả Kim' })
const BESTSELLER = makeBook({ id: 2, slug: 'dac-nhan-tam', title: 'Đắc Nhân Tâm' })
const TOP_RATED = makeBook({ id: 3, slug: 'tuoi-tre', title: 'Tuổi Trẻ Đáng Giá Bao Nhiêu' })

function popular(type: PopularType): Promise<RecommendationList> {
  return Promise.resolve({ source: 'popularity', results: [type === 'bestseller' ? BESTSELLER : TOP_RATED] })
}

function region(name: string) {
  return screen.findByRole('region', { name })
}

beforeEach(() => {
  resetBootstrapSession()
  vi.mocked(refreshSession).mockRejectedValue(new Error('401'))
  setGuestPreferences({ category_ids: [], answered: true })
  vi.mocked(getCategories).mockResolvedValue(CATEGORIES)
  vi.mocked(getHomeRecommendations).mockResolvedValue({ source: 'popularity', results: [HOME_BOOK] })
  vi.mocked(getPopularRecommendations).mockImplementation(popular)
})

describe('trang chủ', () => {
  it('có ba khối Dành cho bạn, Bán chạy, Đánh giá cao và lối tắt thể loại', async () => {
    renderApp('/')

    const forYou = await region('Dành cho bạn')
    expect(await within(forYou).findByRole('link', { name: /Nhà Giả Kim/ })).toHaveAttribute('href', '/books/nha-gia-kim')
    expect(within(await region('Bán chạy')).getByRole('link', { name: /Đắc Nhân Tâm/ })).toBeInTheDocument()
    expect(await within(await region('Đánh giá cao')).findByRole('link', { name: /Tuổi Trẻ/ })).toBeInTheDocument()
    expect(getPopularRecommendations).toHaveBeenCalledWith('bestseller')
    expect(getPopularRecommendations).toHaveBeenCalledWith('top_rated')
    expect(screen.getByRole('link', { name: 'Văn học' })).toHaveAttribute('href', '/books?category=van-hoc')
    // Khối "Sách mới" tạm của B11 đã được thay
    expect(screen.queryByRole('heading', { name: 'Sách mới' })).not.toBeInTheDocument()
  })

  it('khách vãng lai gửi thể loại quan tâm lưu trên trình duyệt; mô tả theo source', async () => {
    setGuestPreferences({ category_ids: [3, 1], answered: true })
    vi.mocked(getHomeRecommendations).mockResolvedValue({ source: 'preference', results: [HOME_BOOK] })
    renderApp('/')

    const forYou = await region('Dành cho bạn')
    expect(await within(forYou).findByText('Theo thể loại bạn quan tâm')).toBeInTheDocument()
    expect(getHomeRecommendations).toHaveBeenCalledWith([1, 3])
    expect(within(forYou).getByRole('button', { name: 'Đổi thể loại' })).toBeInTheDocument()
  })

  it('khách vãng lai chưa chọn thể loại: không gửi category_ids, mô tả là sách phổ biến', async () => {
    renderApp('/')

    const forYou = await region('Dành cho bạn')
    expect(await within(forYou).findByText('Sách bán chạy và được đánh giá cao')).toBeInTheDocument()
    expect(getHomeRecommendations).toHaveBeenCalledWith(undefined)
    expect(within(forYou).getByRole('button', { name: 'Chọn thể loại' })).toBeInTheDocument()
  })

  it('khách hàng không gửi category_ids (kể cả khi trình duyệt còn thể loại của khách vãng lai)', async () => {
    setGuestPreferences({ category_ids: [2], answered: true })
    vi.mocked(refreshSession).mockResolvedValue('token')
    vi.mocked(getMe).mockResolvedValue(makeUser('customer'))
    vi.mocked(getHomeRecommendations).mockResolvedValue({ source: 'hybrid', results: [HOME_BOOK] })
    renderApp('/')

    const forYou = await region('Dành cho bạn')
    expect(await within(forYou).findByText('Dựa trên những sách bạn đã xem, mua và đánh giá')).toBeInTheDocument()
    expect(getHomeRecommendations).toHaveBeenCalledTimes(1)
    expect(getHomeRecommendations).toHaveBeenCalledWith(undefined)
    expect(within(forYou).queryByRole('button', { name: /thể loại/ })).not.toBeInTheDocument()
  })

  it('một khối lỗi thì các khối khác vẫn hiển thị', async () => {
    vi.mocked(getHomeRecommendations).mockRejectedValue(apiError(500, 'INTERNAL_ERROR', 'Lỗi máy chủ'))
    renderApp('/')

    const forYou = await region('Dành cho bạn')
    expect(await within(forYou).findByText('Lỗi máy chủ')).toBeInTheDocument()
    expect(within(forYou).getByRole('button', { name: 'Thử lại' })).toBeInTheDocument()
    expect(await within(await region('Bán chạy')).findByRole('link', { name: /Đắc Nhân Tâm/ })).toBeInTheDocument()
    expect(await within(await region('Đánh giá cao')).findByRole('link', { name: /Tuổi Trẻ/ })).toBeInTheDocument()
  })

  it('khách vãng lai mở lại hộp chọn, đổi thể loại thì "Dành cho bạn" tải lại với thể loại mới', async () => {
    const user = userEvent.setup()
    setGuestPreferences({ category_ids: [1], answered: true })
    renderApp('/')

    const forYou = await region('Dành cho bạn')
    await within(forYou).findByRole('link', { name: /Nhà Giả Kim/ })
    expect(getHomeRecommendations).toHaveBeenLastCalledWith([1])

    await user.click(within(forYou).getByRole('button', { name: 'Đổi thể loại' }))
    const dialog = await screen.findByRole('dialog', { name: 'Bạn thích đọc thể loại nào?' })
    // Lựa chọn cũ được đánh dấu sẵn
    expect(within(dialog).getByRole('button', { name: 'Văn học' })).toHaveAttribute('aria-pressed', 'true')
    await user.click(within(dialog).getByRole('button', { name: 'Thiếu nhi' }))
    await user.click(within(dialog).getByRole('button', { name: 'Lưu (2)' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(getGuestPreferences()).toEqual({ category_ids: [1, 3], answered: true })
    await waitFor(() => expect(getHomeRecommendations).toHaveBeenLastCalledWith([1, 3]))
    expect(within(forYou).getByRole('button', { name: 'Đổi thể loại' })).toBeInTheDocument()
    // Bán chạy, đánh giá cao không phụ thuộc thể loại: không tải lại
    expect(getPopularRecommendations).toHaveBeenCalledTimes(2)
  })

  it('mở lại hộp chọn rồi bấm Hủy thì giữ nguyên thể loại, không tải lại', async () => {
    const user = userEvent.setup()
    setGuestPreferences({ category_ids: [1], answered: true })
    renderApp('/')

    const forYou = await region('Dành cho bạn')
    await within(forYou).findByRole('link', { name: /Nhà Giả Kim/ })
    await user.click(within(forYou).getByRole('button', { name: 'Đổi thể loại' }))
    const dialog = await screen.findByRole('dialog')
    await user.click(within(dialog).getByRole('button', { name: 'Thiếu nhi' }))
    await user.click(within(dialog).getByRole('button', { name: 'Hủy' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(getGuestPreferences()).toEqual({ category_ids: [1], answered: true })
    expect(getHomeRecommendations).toHaveBeenCalledTimes(1)
  })

  it('mở lại hộp chọn được bỏ hết thể loại: quay về sách phổ biến', async () => {
    const user = userEvent.setup()
    setGuestPreferences({ category_ids: [1], answered: true })
    renderApp('/')

    const forYou = await region('Dành cho bạn')
    await within(forYou).findByRole('link', { name: /Nhà Giả Kim/ })
    await user.click(within(forYou).getByRole('button', { name: 'Đổi thể loại' }))
    const dialog = await screen.findByRole('dialog')
    await user.click(within(dialog).getByRole('button', { name: 'Văn học' }))
    await user.click(within(dialog).getByRole('button', { name: 'Lưu' }))

    expect(getGuestPreferences()).toEqual({ category_ids: [], answered: true })
    await waitFor(() => expect(getHomeRecommendations).toHaveBeenLastCalledWith(undefined))
    expect(await within(forYou).findByRole('button', { name: 'Chọn thể loại' })).toBeInTheDocument()
  })
})
