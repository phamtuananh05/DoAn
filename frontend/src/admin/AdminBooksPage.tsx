import { useCallback, useState } from 'react'
import { Link } from 'react-router'
import { getAdminBooks, updateAdminBook } from '../api/admin/books'
import { AdminPageHeader } from '../components/admin/AdminPageHeader'
import { DataTable, type Column } from '../components/admin/DataTable'
import { FilterBar } from '../components/admin/FilterBar'
import { BookCover } from '../components/books/BookCover'
import { Button } from '../components/ui/Button'
import { buttonClasses } from '../components/ui/buttonClasses'
import { Checkbox, Select } from '../components/ui/fields'
import { Pagination } from '../components/ui/Pagination'
import { EmptyState } from '../components/ui/states'
import { useToast } from '../components/ui/toastContext'
import { useAsync } from '../hooks/useAsync'
import { useListParams } from '../hooks/useListParams'
import { errorMessage } from '../lib/apiMessages'
import { formatPrice } from '../lib/format'
import type { AdminBook } from '../types/admin'
import { LOW_STOCK_THRESHOLD } from './bookForm'

// Kích thước trang mặc định của API (03-api.md mục 1.4)
const PAGE_SIZE = 20
const FILTER_KEYS = ['search', 'is_active', 'low_stock'] as const

// Quản lý sách (UC18): danh sách mọi sách (kể cả đã ẩn), ẩn/hiện ngay trên dòng
export function AdminBooksPage() {
  const { showToast } = useToast()
  const { page, filters, hasFilters, setFilters, clearFilters, setPage } = useListParams(FILTER_KEYS)
  const { search, is_active: isActive, low_stock: lowStock } = filters
  const load = useCallback(
    () => getAdminBooks({ search, is_active: isActive, low_stock: lowStock, page: page > 1 ? page : undefined }),
    [search, isActive, lowStock, page],
  )
  const list = useAsync(load)
  const { setData } = list
  const [togglingId, setTogglingId] = useState<number | null>(null)

  async function toggleActive(book: AdminBook) {
    setTogglingId(book.id)
    try {
      // Chỉ gửi is_active, không đụng trường khác
      const updated = await updateAdminBook(book.id, { is_active: !book.is_active })
      setData((prev) =>
        prev && { ...prev, results: prev.results.map((row) => (row.id === book.id ? updated : row)) },
      )
      showToast(updated.is_active ? `Đã hiện sách "${updated.title}"` : `Đã ẩn sách "${updated.title}"`)
    } catch (err) {
      showToast(errorMessage(err), 'error')
    } finally {
      setTogglingId(null)
    }
  }

  const columns: Column<AdminBook>[] = [
    {
      key: 'cover',
      header: <span className="sr-only">Ảnh bìa</span>,
      className: 'w-16',
      cell: (row) => <BookCover src={row.cover_image} title={row.title} className="w-12" />,
    },
    {
      key: 'title',
      header: 'Tên sách',
      cell: (row) => (
        <div className="flex min-w-48 flex-col">
          <Link to={`/admin/books/${row.id}`} className="font-medium text-text hover:text-primary">
            {row.title}
          </Link>
          <span className="text-text-muted">{row.publisher.name}</span>
        </div>
      ),
    },
    {
      key: 'authors',
      header: 'Tác giả',
      cell: (row) => <span className="block min-w-32">{row.authors.map((a) => a.name).join(', ')}</span>,
    },
    {
      key: 'price',
      header: 'Giá',
      className: 'text-right whitespace-nowrap',
      cell: (row) => formatPrice(row.price),
    },
    {
      key: 'stock',
      header: 'Tồn kho',
      className: 'text-right',
      cell: (row) =>
        row.stock <= LOW_STOCK_THRESHOLD ? (
          <span className="font-semibold text-danger" title="Sắp hết hàng">
            {row.stock}
          </span>
        ) : (
          row.stock
        ),
    },
    { key: 'sold', header: 'Đã bán', className: 'text-right', cell: (row) => row.sold_count },
    {
      key: 'status',
      header: 'Trạng thái',
      cell: (row) =>
        row.is_active ? (
          <span className="inline-flex rounded-full bg-success-soft px-2.5 py-0.5 text-xs font-medium whitespace-nowrap text-success">
            Đang bán
          </span>
        ) : (
          <span className="inline-flex rounded-full bg-surface-muted px-2.5 py-0.5 text-xs font-medium whitespace-nowrap text-text-muted">
            Đã ẩn
          </span>
        ),
    },
    {
      key: 'actions',
      header: <span className="sr-only">Thao tác</span>,
      className: 'text-right',
      cell: (row) => (
        <div className="flex justify-end gap-2">
          <Link
            to={`/admin/books/${row.id}`}
            className={buttonClasses('secondary', 'sm')}
            aria-label={`Sửa ${row.title}`}
          >
            Sửa
          </Link>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => void toggleActive(row)}
            loading={togglingId === row.id}
            disabled={togglingId !== null && togglingId !== row.id}
            aria-label={`${row.is_active ? 'Ẩn' : 'Hiện'} ${row.title}`}
          >
            {row.is_active ? 'Ẩn' : 'Hiện'}
          </Button>
          <Link
            to={`/admin/reviews?book=${row.id}`}
            className={buttonClasses('ghost', 'sm')}
            aria-label={`Đánh giá của ${row.title}`}
          >
            Đánh giá
          </Link>
        </div>
      ),
    },
  ]

  const empty = hasFilters ? (
    <EmptyState
      title="Không có kết quả phù hợp"
      description="Không có sách nào khớp với bộ lọc hiện tại."
      action={
        <Button variant="secondary" onClick={clearFilters}>
          Xóa bộ lọc
        </Button>
      }
    />
  ) : (
    <EmptyState
      title="Chưa có sách nào"
      action={
        <Link to="/admin/books/new" className={buttonClasses()}>
          Thêm sách
        </Link>
      }
    />
  )

  const totalPages = list.data ? Math.max(1, Math.ceil(list.data.count / PAGE_SIZE)) : 1

  return (
    <div className="flex flex-col gap-4">
      <AdminPageHeader
        title="Sách"
        description={list.data ? `${list.data.count} sách` : undefined}
        actions={
          <Link to="/admin/books/new" className={buttonClasses()}>
            Thêm sách
          </Link>
        }
      />
      <FilterBar
        search={search}
        onSearch={(value) => setFilters({ search: value })}
        searchLabel="Tìm sách"
        searchPlaceholder="Tên sách hoặc tác giả, không cần dấu"
        hasFilters={hasFilters}
        onClear={clearFilters}
      >
        <div className="sm:w-44">
          <Select label="Trạng thái" value={isActive} onChange={(event) => setFilters({ is_active: event.target.value })}>
            <option value="">Tất cả</option>
            <option value="true">Đang bán</option>
            <option value="false">Đã ẩn</option>
          </Select>
        </div>
        <Checkbox
          label={`Sắp hết hàng (≤ ${LOW_STOCK_THRESHOLD})`}
          checked={lowStock === 'true'}
          onChange={(event) => setFilters({ low_stock: event.target.checked ? 'true' : '' })}
        />
      </FilterBar>
      <DataTable
        caption="Danh sách sách"
        columns={columns}
        rows={list.data?.results ?? null}
        rowKey={(row) => row.id}
        loading={list.loading}
        error={list.error}
        onRetry={list.reload}
        empty={empty}
      />
      <Pagination page={page} totalPages={totalPages} onChange={setPage} />
    </div>
  )
}
