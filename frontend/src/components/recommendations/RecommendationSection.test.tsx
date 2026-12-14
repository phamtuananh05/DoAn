import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Link } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { refreshSession } from '../../api/auth'
import { resetBootstrapSession } from '../../auth/bootstrap'
import { apiError, makeBook, renderApp } from '../../test/utils'
import type { BookSummary } from '../../types/catalog'
import type { RecommendationList } from '../../types/recommendation'
import { RecommendationSection } from './RecommendationSection'

vi.mock('../../api/auth')
vi.mock('../../api/cart')

const loadA = vi.fn<() => Promise<RecommendationList>>()
const loadB = vi.fn<() => Promise<RecommendationList>>()

function Harness({ hideNonCf = false }: { hideNonCf?: boolean }) {
  return (
    <div>
      <Link to="/other">Trang khác</Link>
      <RecommendationSection
        headingId="a"
        title={(source) => (source === 'popularity' ? 'Sách bán chạy' : 'Sách tương tự')}
        cacheKey="a"
        group="shared"
        load={loadA}
        hideWhen={hideNonCf ? (list) => list.source !== 'cf' : undefined}
      />
      <RecommendationSection headingId="b" title="Dành cho bạn" cacheKey="b" group="user" load={loadB} />
    </div>
  )
}

function renderHarness(options: { hideNonCf?: boolean } = {}) {
  return renderApp('/', {
    routes: [
      { path: '/', element: <Harness hideNonCf={options.hideNonCf} /> },
      { path: '/other', element: <Link to="/">Quay lại</Link> },
    ],
  })
}

function list(source: RecommendationList['source'], results: BookSummary[] = [makeBook()]): RecommendationList {
  return { source, results }
}

beforeEach(() => {
  resetBootstrapSession()
  vi.mocked(refreshSession).mockRejectedValue(new Error('401'))
  loadA.mockReset()
  loadB.mockReset()
  loadB.mockResolvedValue(list('preference', [makeBook({ id: 9, slug: 'nha-gia-kim', title: 'Nhà Giả Kim' })]))
})

describe('khối gợi ý', () => {
  it('đang tải hiện khung giữ chỗ, xong thì hiện sách, tiêu đề và mô tả theo source', async () => {
    let finish: (value: RecommendationList) => void = () => {}
    loadA.mockReturnValue(new Promise((resolve) => (finish = resolve)))
    renderHarness()

    expect(await screen.findByLabelText('Đang tải sách tương tự')).toHaveAttribute('aria-busy', 'true')
    finish(list('popularity'))

    const section = await screen.findByRole('region', { name: 'Sách bán chạy' })
    expect(within(section).getByText('Sách bán chạy và được đánh giá cao')).toBeInTheDocument()
    expect(within(section).getByRole('link', { name: /Đắc Nhân Tâm/ })).toHaveAttribute('href', '/books/dac-nhan-tam')
    expect(screen.getByRole('region', { name: 'Dành cho bạn' })).toHaveTextContent('Theo thể loại bạn quan tâm')
  })

  it('lỗi API hiện thông báo và nút Thử lại; khối khác vẫn hiển thị', async () => {
    loadA.mockRejectedValueOnce(apiError(500, 'INTERNAL_ERROR', 'Lỗi máy chủ')).mockResolvedValueOnce(list('cb'))
    renderHarness()

    expect(await screen.findByText('Lỗi máy chủ')).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: /Nhà Giả Kim/ })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
    const section = await screen.findByRole('region', { name: 'Sách tương tự' })
    expect(within(section).getByRole('link', { name: /Đắc Nhân Tâm/ })).toBeInTheDocument()
    expect(loadA).toHaveBeenCalledTimes(2)
  })

  it('danh sách rỗng thì ẩn khối', async () => {
    loadA.mockResolvedValue(list('cb', []))
    renderHarness()

    await screen.findByRole('region', { name: 'Dành cho bạn' })
    await waitFor(() => expect(screen.queryByRole('heading', { name: 'Sách tương tự' })).not.toBeInTheDocument())
    expect(loadA).toHaveBeenCalledTimes(1)
  })

  it('hideWhen ẩn khối theo source (ví dụ không phải cf)', async () => {
    loadA.mockResolvedValue(list('cb'))
    renderHarness({ hideNonCf: true })

    await screen.findByRole('link', { name: /Nhà Giả Kim/ })
    await waitFor(() => expect(loadA).toHaveBeenCalledTimes(1))
    // Khối có thể bị ẩn không hiện khung giữ chỗ (tránh hiện rồi biến mất)
    expect(screen.queryByRole('heading', { name: 'Sách tương tự' })).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Đang tải sách tương tự')).not.toBeInTheDocument()
  })

  it('lỗi hiển thị trong một khối không làm hỏng trang', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    // Dữ liệu sai định dạng làm thẻ sách lỗi khi hiển thị
    const broken = { ...makeBook(), authors: null } as unknown as BookSummary
    loadA.mockResolvedValue(list('cb', [broken]))
    renderHarness()

    expect(await screen.findByText(/Không hiển thị được mục “Sách tương tự”/)).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: /Nhà Giả Kim/ })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Trang khác' })).toBeInTheDocument()
  })

  it('quay lại trang trong thời hạn thì dùng bộ nhớ đệm, không gọi lại API', async () => {
    loadA.mockResolvedValue(list('cb'))
    renderHarness()
    await screen.findByRole('region', { name: 'Sách tương tự' })

    await userEvent.click(screen.getByRole('link', { name: 'Trang khác' }))
    await userEvent.click(await screen.findByRole('link', { name: 'Quay lại' }))

    expect(await screen.findByRole('region', { name: 'Sách tương tự' })).toBeInTheDocument()
    expect(loadA).toHaveBeenCalledTimes(1)
    expect(loadB).toHaveBeenCalledTimes(1)
  })
})
