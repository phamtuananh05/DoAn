import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createAdminBook, getAdminBook, getAdminBooks, updateAdminBook, uploadBookCover } from '../api/admin/books'
import { getTaxonomyList } from '../api/admin/taxonomy'
import { getMe, refreshSession } from '../api/auth'
import { resetBootstrapSession } from '../auth/bootstrap'
import { apiError, makeUser, paginated, renderApp } from '../test/utils'
import type { AdminBookDetail, AdminCategory, TaxonomyKind } from '../types/admin'
// Nạp sẵn trang tải riêng (React.lazy): lần biên dịch đầu có thể lâu hơn thời gian chờ của findBy
import './AdminBookFormPage'
import './AdminBooksPage'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/admin/books')
vi.mock('../api/admin/taxonomy')

const BOOK: AdminBookDetail = {
  id: 5,
  slug: 'dac-nhan-tam',
  title: 'Đắc Nhân Tâm',
  authors: [
    { id: 2, name: 'Dale Carnegie' },
    { id: 8, name: 'Nguyễn Hiến Lê' },
  ],
  cover_image: null,
  price: 86000,
  stock: 3,
  avg_rating: 4.5,
  rating_count: 2,
  sold_count: 10,
  publisher: { id: 3, name: 'NXB Trẻ' },
  categories: [{ id: 1, name: 'Kỹ năng sống', slug: 'ky-nang-song' }],
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
  description: 'Sách về giao tiếp.',
  publish_year: 2020,
  pages: 320,
}

const CATEGORIES: AdminCategory[] = [
  { id: 1, name: 'Kỹ năng sống', slug: 'ky-nang-song', description: '', book_count: 4 },
  { id: 4, name: 'Tâm lý', slug: 'tam-ly', description: '', book_count: 2 },
]

const originalCreateObjectURL = URL.createObjectURL
const originalRevokeObjectURL = URL.revokeObjectURL

beforeEach(() => {
  resetBootstrapSession()
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser('admin'))
  vi.mocked(getAdminBook).mockResolvedValue(BOOK)
  vi.mocked(getAdminBooks).mockResolvedValue(paginated([]))
  vi.mocked(getTaxonomyList).mockImplementation(async (kind: TaxonomyKind) => {
    if (kind === 'categories') return paginated(CATEGORIES)
    if (kind === 'authors') return paginated([{ id: 11, name: 'Nguyễn Nhật Ánh', bio: '', book_count: 3 }])
    return paginated([{ id: 7, name: 'NXB Kim Đồng', book_count: 9 }])
  })
  // jsdom chưa có URL.createObjectURL (xem trước ảnh bìa)
  URL.createObjectURL = vi.fn(() => 'blob:xem-truoc')
  URL.revokeObjectURL = vi.fn()
})

afterEach(() => {
  URL.createObjectURL = originalCreateObjectURL
  URL.revokeObjectURL = originalRevokeObjectURL
})

async function openEdit() {
  const result = renderApp('/admin/books/5')
  await screen.findByRole('heading', { name: 'Sửa sách' })
  // Chờ danh sách thể loại để form ổn định
  await screen.findByRole('checkbox', { name: 'Tâm lý' })
  return result
}

function imageFile(name = 'bia.png', type = 'image/png', size = 1000): File {
  return new File([new Uint8Array(size)], name, { type })
}

describe('sửa sách', () => {
  it('luôn tải sách từ server khi mở và hiện tồn kho hiện tại', async () => {
    await openEdit()

    expect(getAdminBook).toHaveBeenCalledWith(5)
    expect(screen.getByText('Tồn kho hiện tại: 3')).toBeInTheDocument()
    expect(screen.getByLabelText('Tồn kho mới')).toHaveValue('3')
    expect(screen.getByLabelText('Tên sách')).toHaveValue('Đắc Nhân Tâm')
    expect(screen.getByRole('checkbox', { name: 'Kỹ năng sống' })).toBeChecked()
    expect(screen.getByRole('checkbox', { name: 'Tâm lý' })).not.toBeChecked()
    expect(getTaxonomyList).toHaveBeenCalledWith('categories', { page_size: 100, page: undefined })
  })

  it('đổi tên mà không đổi tồn kho thì PATCH không có stock', async () => {
    const user = userEvent.setup()
    vi.mocked(updateAdminBook).mockResolvedValue({ ...BOOK, title: 'Đắc Nhân Tâm (tái bản)', stock: 2 })
    await openEdit()

    await user.type(screen.getByLabelText('Tên sách'), ' (tái bản)')
    await user.click(screen.getByRole('button', { name: 'Lưu thay đổi' }))

    expect(updateAdminBook).toHaveBeenCalledWith(5, { title: 'Đắc Nhân Tâm (tái bản)' })
    expect(await screen.findByText('Đã lưu sách')).toBeInTheDocument()
    // Form cập nhật theo dữ liệu server trả về
    expect(screen.getByText('Tồn kho hiện tại: 2')).toBeInTheDocument()
    expect(screen.getByLabelText('Tồn kho mới')).toHaveValue('2')
  })

  it('đổi tồn kho thì PATCH có stock', async () => {
    const user = userEvent.setup()
    vi.mocked(updateAdminBook).mockResolvedValue({ ...BOOK, stock: 20 })
    await openEdit()

    const stock = screen.getByLabelText('Tồn kho mới')
    await user.clear(stock)
    await user.type(stock, '20')
    await user.click(screen.getByRole('button', { name: 'Lưu thay đổi' }))

    expect(updateAdminBook).toHaveBeenCalledWith(5, { stock: 20 })
  })

  it('giữ thứ tự tác giả từ API (không theo tên, không theo id); sửa giá thì không gửi author_ids', async () => {
    const user = userEvent.setup()
    // Thứ tự API: id 8 "Zed" trước id 2 "An" (ngược cả tên lẫn id)
    const book: AdminBookDetail = {
      ...BOOK,
      authors: [
        { id: 8, name: 'Zed' },
        { id: 2, name: 'An' },
      ],
    }
    vi.mocked(getAdminBook).mockResolvedValue(book)
    vi.mocked(updateAdminBook).mockResolvedValue({ ...book, price: 99000 })
    await openEdit()

    const chosen = screen.getByRole('list', { name: 'Tác giả đã chọn' })
    const names = () => within(chosen).getAllByRole('listitem').map((li) => li.textContent?.replace(/\d\.|↑|↓/g, ''))
    expect(names()).toEqual(['Zed', 'An'])

    const price = screen.getByLabelText('Giá bán (VNĐ)')
    await user.clear(price)
    await user.type(price, '99000')
    await user.click(screen.getByRole('button', { name: 'Lưu thay đổi' }))

    expect(updateAdminBook).toHaveBeenCalledWith(5, { price: 99000 })
    expect(await screen.findByText('Đã lưu sách')).toBeInTheDocument()
    expect(names()).toEqual(['Zed', 'An'])
  })

  it('author_ids theo thứ tự sau khi đổi ↑/↓; thể loại thêm vào category_ids', async () => {
    const user = userEvent.setup()
    vi.mocked(updateAdminBook).mockResolvedValue(BOOK)
    await openEdit()

    await user.click(screen.getByRole('button', { name: 'Đưa Dale Carnegie xuống' }))
    const chosen = screen.getByRole('list', { name: 'Tác giả đã chọn' })
    expect(within(chosen).getAllByRole('listitem').map((li) => li.textContent?.replace(/\d\.|↑|↓/g, ''))).toEqual([
      'Nguyễn Hiến Lê',
      'Dale Carnegie',
    ])
    await user.click(screen.getByRole('checkbox', { name: 'Tâm lý' }))
    await user.click(screen.getByRole('button', { name: 'Lưu thay đổi' }))

    expect(updateAdminBook).toHaveBeenCalledWith(5, { author_ids: [8, 2], category_ids: [1, 4] })
  })

  it('thêm tác giả bằng ô tìm (chờ gõ xong) rồi bỏ tác giả khác', async () => {
    const user = userEvent.setup()
    vi.mocked(updateAdminBook).mockResolvedValue(BOOK)
    await openEdit()

    await user.type(screen.getByLabelText('Tác giả'), 'nhat anh')
    const suggestion = await screen.findByRole('button', { name: 'Nguyễn Nhật Ánh' })
    expect(getTaxonomyList).toHaveBeenCalledWith('authors', { search: 'nhat anh', page_size: 10 })
    // Chỉ gọi một lần cho cả chuỗi vừa gõ
    expect(vi.mocked(getTaxonomyList).mock.calls.filter(([kind]) => kind === 'authors')).toHaveLength(1)
    await user.click(suggestion)
    await user.click(screen.getByRole('button', { name: 'Bỏ Dale Carnegie' }))
    await user.click(screen.getByRole('button', { name: 'Lưu thay đổi' }))

    expect(updateAdminBook).toHaveBeenCalledWith(5, { author_ids: [8, 11] })
  })

  it('lỗi từng trường hiện dưới ô; lỗi "vừa bị xóa" hiện ở đầu form', async () => {
    const user = userEvent.setup()
    vi.mocked(updateAdminBook).mockRejectedValueOnce(
      apiError(400, 'VALIDATION_ERROR', 'Dữ liệu không hợp lệ.', { price: ['Giá không hợp lệ.'] }),
    )
    await openEdit()

    const price = screen.getByLabelText('Giá bán (VNĐ)')
    await user.clear(price)
    await user.type(price, '90000')
    await user.click(screen.getByRole('button', { name: 'Lưu thay đổi' }))

    expect(await screen.findByText('Giá không hợp lệ.')).toBeInTheDocument()
    expect(price).toHaveAttribute('aria-invalid', 'true')

    vi.mocked(updateAdminBook).mockRejectedValueOnce(
      apiError(400, 'VALIDATION_ERROR', 'Dữ liệu không hợp lệ.', {
        non_field_errors: ['Tác giả, thể loại hoặc nhà xuất bản vừa bị xóa. Vui lòng tải lại và thử lại.'],
      }),
    )
    await user.click(screen.getByRole('button', { name: 'Lưu thay đổi' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('vừa bị xóa')
  })

  it('sách không tồn tại thì báo không tìm thấy', async () => {
    vi.mocked(getAdminBook).mockRejectedValue(apiError(404, 'NOT_FOUND', 'Không tìm thấy sách.'))
    renderApp('/admin/books/999')

    expect(await screen.findByRole('heading', { name: 'Không tìm thấy sách' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Về danh sách sách' })).toHaveAttribute('href', '/admin/books')
  })
})

describe('thêm sách', () => {
  it('form trống thì báo lỗi, không gửi', async () => {
    const user = userEvent.setup()
    renderApp('/admin/books/new')

    await user.click(await screen.findByRole('button', { name: 'Thêm sách' }))

    expect(screen.getByText('Vui lòng nhập tên sách.')).toBeInTheDocument()
    expect(screen.getByText('Vui lòng chọn ít nhất một tác giả.')).toBeInTheDocument()
    expect(screen.getByText('Vui lòng chọn nhà xuất bản.')).toBeInTheDocument()
    expect(createAdminBook).not.toHaveBeenCalled()
  })

  it('thêm thành công thì gửi đủ dữ liệu và chuyển sang trang sửa, không hỏi rời trang', async () => {
    const user = userEvent.setup()
    const created: AdminBookDetail = { ...BOOK, id: 9, title: 'Mắt Biếc', authors: [{ id: 11, name: 'Nguyễn Nhật Ánh' }] }
    vi.mocked(createAdminBook).mockResolvedValue(created)
    vi.mocked(getAdminBook).mockResolvedValue(created)
    const { router } = renderApp('/admin/books/new')

    await user.type(await screen.findByLabelText('Tên sách'), 'Mắt Biếc')
    await user.type(screen.getByLabelText('Mô tả'), 'Truyện dài.')
    await user.type(screen.getByLabelText('Giá bán (VNĐ)'), '110000')
    await user.type(screen.getByLabelText('Tồn kho'), '15')
    await user.type(screen.getByLabelText('Tác giả'), 'anh')
    await user.click(await screen.findByRole('button', { name: 'Nguyễn Nhật Ánh' }))
    await user.type(screen.getByLabelText('Nhà xuất bản'), 'kim dong')
    await user.click(await screen.findByRole('button', { name: 'NXB Kim Đồng' }))
    await user.click(screen.getByRole('checkbox', { name: 'Tâm lý' }))
    await user.click(screen.getByRole('button', { name: 'Thêm sách' }))

    expect(createAdminBook).toHaveBeenCalledWith({
      title: 'Mắt Biếc',
      description: 'Truyện dài.',
      price: 110000,
      stock: 15,
      publisher_id: 7,
      author_ids: [11],
      category_ids: [4],
      publish_year: null,
      pages: null,
      is_active: true,
    })
    expect(await screen.findByRole('heading', { name: 'Sửa sách' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/admin/books/9')
    expect(screen.getByText('Đã thêm sách')).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(getAdminBook).toHaveBeenCalledWith(9)
  })
})

describe('ảnh bìa', () => {
  it('chọn ảnh thì xem trước; tải lên thành công thì hiện ảnh mới', async () => {
    const user = userEvent.setup()
    vi.mocked(uploadBookCover).mockResolvedValue({ ...BOOK, cover_image: '/media/covers/5-moi.png' })
    await openEdit()

    const file = imageFile()
    await user.upload(screen.getByLabelText('Chọn ảnh bìa'), file)

    expect(screen.getByRole('img', { name: 'Xem trước ảnh bìa mới' })).toHaveAttribute('src', 'blob:xem-truoc')
    await user.click(screen.getByRole('button', { name: 'Tải ảnh lên' }))

    expect(uploadBookCover).toHaveBeenCalledWith(5, file)
    expect(await screen.findByText('Đã cập nhật ảnh bìa')).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'Bìa sách Đắc Nhân Tâm' })).toHaveAttribute('src', '/media/covers/5-moi.png')
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:xem-truoc')
  })

  it('server trả INVALID_FILE thì hiện details.file dưới ô chọn ảnh', async () => {
    const user = userEvent.setup()
    vi.mocked(uploadBookCover).mockRejectedValue(
      apiError(400, 'INVALID_FILE', 'Tệp không phải ảnh hợp lệ.', { file: ['Tệp không phải ảnh hợp lệ (đã kiểm tra nội dung).'] }),
    )
    await openEdit()

    await user.upload(screen.getByLabelText('Chọn ảnh bìa'), imageFile())
    await user.click(screen.getByRole('button', { name: 'Tải ảnh lên' }))

    expect(await screen.findByText('Tệp không phải ảnh hợp lệ (đã kiểm tra nội dung).')).toBeInTheDocument()
    expect(screen.getByLabelText('Chọn ảnh bìa')).toHaveAttribute('aria-invalid', 'true')
  })

  it('file sai định dạng hoặc quá 2 MB thì báo ngay, không gửi', async () => {
    const user = userEvent.setup({ applyAccept: false })
    await openEdit()

    await user.upload(screen.getByLabelText('Chọn ảnh bìa'), imageFile('bia.gif', 'image/gif'))
    expect(screen.getByText('Ảnh bìa phải có định dạng JPG, PNG hoặc WebP.')).toBeInTheDocument()

    await user.upload(screen.getByLabelText('Chọn ảnh bìa'), imageFile('to.jpg', 'image/jpeg', 2 * 1024 * 1024 + 1))
    expect(screen.getByText('Ảnh bìa tối đa 2 MB.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Tải ảnh lên' })).not.toBeInTheDocument()
    expect(uploadBookCover).not.toHaveBeenCalled()
  })

  it('trang thêm sách chưa cho tải ảnh bìa', async () => {
    renderApp('/admin/books/new')
    expect(await screen.findByText('Tải ảnh bìa sau khi đã thêm sách.')).toBeInTheDocument()
    expect(screen.queryByLabelText('Chọn ảnh bìa')).not.toBeInTheDocument()
  })
})

describe('cảnh báo rời trang khi chưa lưu', () => {
  function sidebarLink(name: string) {
    return within(screen.getByRole('navigation', { name: 'Quản trị' })).getByRole('link', { name })
  }

  it('đã sửa rồi bấm liên kết thanh bên thì hỏi; "Ở lại" giữ dữ liệu, "Rời trang" chuyển đi', async () => {
    const user = userEvent.setup()
    const { router } = await openEdit()

    await user.type(screen.getByLabelText('Tên sách'), '!')
    await user.click(sidebarLink('Sách'))

    const dialog = await screen.findByRole('dialog', { name: 'Rời trang mà không lưu?' })
    await user.click(within(dialog).getByRole('button', { name: 'Ở lại' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/admin/books/5')
    expect(screen.getByLabelText('Tên sách')).toHaveValue('Đắc Nhân Tâm!')

    await user.click(sidebarLink('Sách'))
    await user.click(
      within(await screen.findByRole('dialog', { name: 'Rời trang mà không lưu?' })).getByRole('button', {
        name: 'Rời trang',
      }),
    )
    await waitFor(() => expect(router.state.location.pathname).toBe('/admin/books'))
  })

  it('đã chọn ảnh bìa mà chưa tải lên cũng hỏi', async () => {
    const user = userEvent.setup()
    await openEdit()

    await user.upload(screen.getByLabelText('Chọn ảnh bìa'), imageFile())
    await user.click(sidebarLink('Thể loại'))

    expect(await screen.findByRole('dialog', { name: 'Rời trang mà không lưu?' })).toBeInTheDocument()
  })

  it('chưa sửa gì thì chuyển trang không hỏi', async () => {
    const user = userEvent.setup()
    const { router } = await openEdit()

    await user.click(sidebarLink('Sách'))

    await waitFor(() => expect(router.state.location.pathname).toBe('/admin/books'))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('vừa lưu xong thì chuyển trang không hỏi', async () => {
    const user = userEvent.setup()
    vi.mocked(updateAdminBook).mockResolvedValue({ ...BOOK, title: 'Đắc Nhân Tâm!' })
    const { router } = await openEdit()

    await user.type(screen.getByLabelText('Tên sách'), '!')
    await user.click(screen.getByRole('button', { name: 'Lưu thay đổi' }))
    await screen.findByText('Đã lưu sách')
    await user.click(sidebarLink('Sách'))

    await waitFor(() => expect(router.state.location.pathname).toBe('/admin/books'))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('có thay đổi thì chặn beforeunload; không có thì không chặn', async () => {
    const user = userEvent.setup()
    await openEdit()

    const clean = new Event('beforeunload', { cancelable: true })
    fireEvent(window, clean)
    expect(clean.defaultPrevented).toBe(false)

    await user.type(screen.getByLabelText('Tên sách'), '!')
    const dirty = new Event('beforeunload', { cancelable: true })
    fireEvent(window, dirty)
    expect(dirty.defaultPrevented).toBe(true)
  })
})
