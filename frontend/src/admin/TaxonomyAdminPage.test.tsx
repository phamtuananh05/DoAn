import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createTaxonomy, deleteTaxonomy, getTaxonomyList, updateTaxonomy } from '../api/admin/taxonomy'
import { getMe, refreshSession } from '../api/auth'
import { resetBootstrapSession } from '../auth/bootstrap'
import { apiError, makeUser, paginated, renderApp } from '../test/utils'
import type { AdminAuthor, AdminCategory, AdminPublisher } from '../types/admin'
import type { Role } from '../types/auth'
// Nạp sẵn trang tải riêng (React.lazy): lần biên dịch đầu có thể lâu hơn thời gian chờ của findBy
import './TaxonomyAdminPage'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/admin/taxonomy')

const CATEGORY: AdminCategory = {
  id: 4,
  name: 'Kinh tế',
  slug: 'kinh-te',
  description: 'Sách kinh tế, quản trị.',
  book_count: 0,
}
const AUTHOR: AdminAuthor = { id: 7, name: 'Nguyễn Nhật Ánh', bio: 'Nhà văn.', book_count: 12 }
const PUBLISHER: AdminPublisher = { id: 3, name: 'NXB Trẻ', book_count: 5 }

beforeEach(() => {
  resetBootstrapSession()
})

function loggedInAs(role: Role = 'admin') {
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser(role))
}

function rowOf(name: string): HTMLElement {
  const row = screen.getByRole('cell', { name: new RegExp(name) }).closest('tr')
  if (!row) throw new Error(`Không có dòng ${name}`)
  return row
}

describe('khu quản trị', () => {
  it('thanh bên có đủ các mục quản trị; trang tải riêng vẫn hiện', async () => {
    loggedInAs()
    vi.mocked(getTaxonomyList).mockResolvedValue(paginated([CATEGORY]))
    renderApp('/admin/categories')

    expect(await screen.findByRole('heading', { name: 'Thể loại' })).toBeInTheDocument()
    const nav = screen.getByRole('navigation', { name: 'Quản trị' })
    const links = within(nav).getAllByRole('link').map((link) => [link.textContent, link.getAttribute('href')])
    expect(links).toEqual([
      ['Tổng quan', '/admin'],
      ['Sách', '/admin/books'],
      ['Thể loại', '/admin/categories'],
      ['Tác giả', '/admin/authors'],
      ['Nhà xuất bản', '/admin/publishers'],
      ['Đơn hàng', '/admin/orders'],
      ['Người dùng', '/admin/users'],
      ['Đánh giá', '/admin/reviews'],
      ['Mô hình gợi ý', '/admin/recommender'],
      ['Tài khoản', '/account'],
      ['Về cửa hàng', '/'],
    ])
    expect(within(nav).getByRole('link', { name: 'Thể loại' })).toHaveAttribute('aria-current', 'page')
  })

  it('khách hàng vào trang thể loại quản trị thì thấy không có quyền, không gọi API', async () => {
    loggedInAs('customer')
    renderApp('/admin/categories')

    expect(await screen.findByRole('heading', { name: 'Không có quyền truy cập' })).toBeInTheDocument()
    expect(getTaxonomyList).not.toHaveBeenCalled()
  })
})

describe('danh sách thể loại, tác giả, nhà xuất bản', () => {
  it('hiện tên, slug, mô tả, số sách', async () => {
    loggedInAs()
    vi.mocked(getTaxonomyList).mockResolvedValue(paginated([CATEGORY]))
    renderApp('/admin/categories')

    expect(await screen.findByText('Kinh tế')).toBeInTheDocument()
    expect(screen.getByText('kinh-te')).toBeInTheDocument()
    expect(screen.getByText('Sách kinh tế, quản trị.')).toBeInTheDocument()
    expect(getTaxonomyList).toHaveBeenCalledWith('categories', { search: '', page: undefined })
  })

  it('tìm kiếm gửi search, đưa lên URL và về trang 1', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(getTaxonomyList).mockResolvedValue(paginated([AUTHOR], 45))
    const { router } = renderApp('/admin/authors?page=2')

    expect(await screen.findByText('Nguyễn Nhật Ánh')).toBeInTheDocument()
    expect(getTaxonomyList).toHaveBeenLastCalledWith('authors', { search: '', page: 2 })

    await user.type(screen.getByLabelText('Tìm tác giả'), 'nguyen nhat anh')
    await user.click(screen.getByRole('button', { name: 'Tìm' }))

    await waitFor(() =>
      expect(getTaxonomyList).toHaveBeenLastCalledWith('authors', { search: 'nguyen nhat anh', page: undefined }),
    )
    expect(router.state.location.search).toBe('?search=nguyen+nhat+anh')
  })

  it('không có kết quả khi đang lọc thì có nút xóa bộ lọc', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(getTaxonomyList).mockResolvedValue(paginated([]))
    const { router } = renderApp('/admin/publishers?search=abc')

    expect(await screen.findByRole('heading', { name: 'Không có kết quả phù hợp' })).toBeInTheDocument()
    await user.click(screen.getAllByRole('button', { name: 'Xóa bộ lọc' })[0])

    expect(router.state.location.search).toBe('')
  })

  it('nhà xuất bản không có cột mô tả', async () => {
    loggedInAs()
    vi.mocked(getTaxonomyList).mockResolvedValue(paginated([PUBLISHER]))
    renderApp('/admin/publishers')

    expect(await screen.findByText('NXB Trẻ')).toBeInTheDocument()
    const headers = screen.getAllByRole('columnheader').map((th) => th.textContent)
    expect(headers).toEqual(['Tên', 'Số sách', 'Thao tác'])
  })
})

describe('thêm, sửa', () => {
  it('thêm thể loại gửi tên, mô tả đã cắt khoảng trắng rồi tải lại danh sách', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(getTaxonomyList).mockResolvedValue(paginated([CATEGORY]))
    vi.mocked(createTaxonomy).mockResolvedValue({ ...CATEGORY, id: 9, name: 'Tâm lý' })
    renderApp('/admin/categories')

    await user.click(await screen.findByRole('button', { name: 'Thêm thể loại' }))
    const dialog = screen.getByRole('dialog', { name: 'Thêm thể loại' })
    await user.type(within(dialog).getByLabelText('Tên'), '  Tâm lý ')
    await user.type(within(dialog).getByLabelText('Mô tả'), 'Sách tâm lý học')
    await user.click(within(dialog).getByRole('button', { name: 'Thêm' }))

    expect(createTaxonomy).toHaveBeenCalledWith('categories', { name: 'Tâm lý', description: 'Sách tâm lý học' })
    expect(await screen.findByText('Đã thêm thể loại')).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(getTaxonomyList).toHaveBeenCalledTimes(2)
  })

  it('tên trống thì không gửi', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(getTaxonomyList).mockResolvedValue(paginated([PUBLISHER]))
    renderApp('/admin/publishers')

    await user.click(await screen.findByRole('button', { name: 'Thêm nhà xuất bản' }))
    const dialog = screen.getByRole('dialog')
    await user.type(within(dialog).getByLabelText('Tên'), '   ')
    await user.click(within(dialog).getByRole('button', { name: 'Thêm' }))

    expect(within(dialog).getByText('Vui lòng nhập tên nhà xuất bản.')).toBeInTheDocument()
    expect(createTaxonomy).not.toHaveBeenCalled()
  })

  it('tên trùng (VALIDATION_ERROR ở name) hiện lỗi dưới ô tên', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(getTaxonomyList).mockResolvedValue(paginated([PUBLISHER]))
    vi.mocked(createTaxonomy).mockRejectedValue(
      apiError(400, 'VALIDATION_ERROR', 'Dữ liệu không hợp lệ', { name: ['Nhà xuất bản đã tồn tại.'] }),
    )
    renderApp('/admin/publishers')

    await user.click(await screen.findByRole('button', { name: 'Thêm nhà xuất bản' }))
    const dialog = screen.getByRole('dialog')
    await user.type(within(dialog).getByLabelText('Tên'), 'nxb trẻ')
    await user.click(within(dialog).getByRole('button', { name: 'Thêm' }))

    expect(await within(dialog).findByText('Nhà xuất bản đã tồn tại.')).toBeInTheDocument()
    expect(within(dialog).getByLabelText('Tên')).toHaveAttribute('aria-invalid', 'true')
  })

  it('sửa chỉ gửi trường đã đổi', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(getTaxonomyList).mockResolvedValue(paginated([AUTHOR]))
    vi.mocked(updateTaxonomy).mockResolvedValue({ ...AUTHOR, bio: 'Nhà văn Việt Nam.' })
    renderApp('/admin/authors')

    await user.click(await screen.findByRole('button', { name: 'Sửa Nguyễn Nhật Ánh' }))
    const dialog = screen.getByRole('dialog', { name: 'Sửa tác giả' })
    expect(within(dialog).getByLabelText('Tên')).toHaveValue('Nguyễn Nhật Ánh')
    const bio = within(dialog).getByLabelText('Tiểu sử')
    await user.clear(bio)
    await user.type(bio, 'Nhà văn Việt Nam.')
    await user.click(within(dialog).getByRole('button', { name: 'Lưu' }))

    expect(updateTaxonomy).toHaveBeenCalledWith('authors', 7, { bio: 'Nhà văn Việt Nam.' })
    expect(await screen.findByText('Đã lưu tác giả')).toBeInTheDocument()
  })

  it('sửa mà không đổi gì thì đóng hộp, không gửi', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(getTaxonomyList).mockResolvedValue(paginated([AUTHOR]))
    renderApp('/admin/authors')

    await user.click(await screen.findByRole('button', { name: 'Sửa Nguyễn Nhật Ánh' }))
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Lưu' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(updateTaxonomy).not.toHaveBeenCalled()
  })
})

describe('xóa', () => {
  it('xóa phải qua hộp xác nhận, xong thì tải lại danh sách', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(getTaxonomyList).mockResolvedValue(paginated([CATEGORY]))
    vi.mocked(deleteTaxonomy).mockResolvedValue()
    renderApp('/admin/categories')

    await user.click(await screen.findByRole('button', { name: 'Xóa Kinh tế' }))
    expect(deleteTaxonomy).not.toHaveBeenCalled()
    const dialog = screen.getByRole('dialog', { name: 'Xóa thể loại?' })
    await user.click(within(dialog).getByRole('button', { name: 'Xóa' }))

    expect(deleteTaxonomy).toHaveBeenCalledWith('categories', 4)
    expect(await screen.findByText('Đã xóa thể loại "Kinh tế"')).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(getTaxonomyList).toHaveBeenCalledTimes(2)
  })

  it('bấm "Không xóa" thì không gọi API', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(getTaxonomyList).mockResolvedValue(paginated([CATEGORY]))
    renderApp('/admin/categories')

    await user.click(await screen.findByRole('button', { name: 'Xóa Kinh tế' }))
    await user.click(screen.getByRole('button', { name: 'Không xóa' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(deleteTaxonomy).not.toHaveBeenCalled()
  })

  it('còn sách (IN_USE) thì báo số sách, giữ dòng và cập nhật số sách', async () => {
    const user = userEvent.setup()
    loggedInAs()
    vi.mocked(getTaxonomyList).mockResolvedValue(paginated([{ ...PUBLISHER, book_count: 0 }]))
    vi.mocked(deleteTaxonomy).mockRejectedValue(
      apiError(400, 'IN_USE', 'Còn sách liên kết, không thể xóa', { book_count: 3 }),
    )
    renderApp('/admin/publishers')

    await user.click(await screen.findByRole('button', { name: 'Xóa NXB Trẻ' }))
    const dialog = screen.getByRole('dialog')
    await user.click(within(dialog).getByRole('button', { name: 'Xóa' }))

    expect(await within(dialog).findByRole('alert')).toHaveTextContent(
      'Không thể xóa: còn 3 sách liên kết (kể cả sách đã ẩn).',
    )
    await user.click(within(dialog).getByRole('button', { name: 'Không xóa' }))
    expect(within(rowOf('NXB Trẻ')).getByText('3')).toBeInTheDocument()
    expect(getTaxonomyList).toHaveBeenCalledTimes(1)
  })
})
