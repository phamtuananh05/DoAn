import { useCallback } from 'react'
import { Link } from 'react-router'
import { getAdminOrders } from '../api/admin/orders'
import { AdminPageHeader } from '../components/admin/AdminPageHeader'
import { DataTable, type Column } from '../components/admin/DataTable'
import { FilterBar } from '../components/admin/FilterBar'
import { OrderStatusBadge } from '../components/orders/OrderStatusBadge'
import { Button } from '../components/ui/Button'
import { Select, TextField } from '../components/ui/fields'
import { Pagination } from '../components/ui/Pagination'
import { EmptyState } from '../components/ui/states'
import { useAsync } from '../hooks/useAsync'
import { useListParams } from '../hooks/useListParams'
import { formatDateTime, formatPrice, ORDER_STATUS_LABELS } from '../lib/format'
import type { AdminOrder } from '../types/admin'
import type { OrderStatus } from '../types/order'

// Kích thước trang mặc định của API (03-api.md mục 1.4)
const PAGE_SIZE = 20
const FILTER_KEYS = ['search', 'status', 'from', 'to'] as const
const STATUSES = Object.keys(ORDER_STATUS_LABELS) as OrderStatus[]

const DATE_RANGE_ERROR = 'Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.'

// Quản lý đơn hàng (UC22): danh sách, lọc trạng thái, tìm, khoảng ngày đặt
export function AdminOrdersPage() {
  const { page, filters, hasFilters, setFilters, clearFilters, setPage } = useListParams(FILTER_KEYS)
  const { search, status, from, to } = filters
  // Chuỗi YYYY-MM-DD so sánh được trực tiếp; sai thứ tự thì báo ngay, không gọi API
  const rangeError = from && to && from > to ? DATE_RANGE_ERROR : ''
  const load = useCallback(
    () => getAdminOrders({ search, status, from, to, page: page > 1 ? page : undefined }),
    [search, status, from, to, page],
  )
  const list = useAsync(load, { enabled: !rangeError })

  const columns: Column<AdminOrder>[] = [
    {
      key: 'code',
      header: 'Mã đơn',
      className: 'whitespace-nowrap',
      cell: (row) => (
        <Link to={`/admin/orders/${row.code}`} className="font-medium text-primary hover:text-primary-hover">
          {row.code}
        </Link>
      ),
    },
    {
      key: 'user',
      header: 'Khách hàng',
      cell: (row) => (
        <div className="flex min-w-40 flex-col">
          <span>{row.user.full_name || row.user.email}</span>
          {row.user.full_name && <span className="text-text-muted">{row.user.email}</span>}
        </div>
      ),
    },
    { key: 'recipient', header: 'Người nhận', cell: (row) => <span className="block min-w-32">{row.recipient_name}</span> },
    { key: 'phone', header: 'Số điện thoại', className: 'whitespace-nowrap', cell: (row) => row.recipient_phone },
    {
      key: 'created',
      header: 'Ngày đặt',
      className: 'whitespace-nowrap',
      cell: (row) => formatDateTime(row.created_at),
    },
    {
      key: 'total',
      header: 'Tổng tiền',
      className: 'text-right whitespace-nowrap',
      cell: (row) => formatPrice(row.total_amount),
    },
    { key: 'status', header: 'Trạng thái', cell: (row) => <OrderStatusBadge status={row.status} /> },
  ]

  const empty = hasFilters ? (
    <EmptyState
      title="Không có kết quả phù hợp"
      description="Không có đơn hàng nào khớp với bộ lọc hiện tại."
      action={
        <Button variant="secondary" onClick={clearFilters}>
          Xóa bộ lọc
        </Button>
      }
    />
  ) : (
    <EmptyState title="Chưa có đơn hàng nào" />
  )

  const totalPages = list.data ? Math.max(1, Math.ceil(list.data.count / PAGE_SIZE)) : 1

  return (
    <div className="flex flex-col gap-4">
      <AdminPageHeader
        title="Đơn hàng"
        description={list.data && !rangeError ? `${list.data.count} đơn hàng` : undefined}
      />
      <FilterBar
        search={search}
        onSearch={(value) => setFilters({ search: value })}
        searchLabel="Tìm đơn hàng"
        searchPlaceholder="Mã đơn, tên người nhận, số điện thoại"
        hasFilters={hasFilters}
        onClear={clearFilters}
      >
        <div className="sm:w-44">
          <Select label="Trạng thái" value={status} onChange={(event) => setFilters({ status: event.target.value })}>
            <option value="">Tất cả</option>
            {STATUSES.map((value) => (
              <option key={value} value={value}>
                {ORDER_STATUS_LABELS[value]}
              </option>
            ))}
          </Select>
        </div>
        <div className="sm:w-44">
          <TextField
            label="Từ ngày"
            type="date"
            value={from}
            max={to || undefined}
            onChange={(event) => setFilters({ from: event.target.value })}
          />
        </div>
        <div className="sm:w-44">
          <TextField
            label="Đến ngày"
            type="date"
            value={to}
            min={from || undefined}
            error={rangeError || undefined}
            onChange={(event) => setFilters({ to: event.target.value })}
          />
        </div>
      </FilterBar>
      {!rangeError && (
        <>
          <DataTable
            caption="Danh sách đơn hàng"
            columns={columns}
            rows={list.data?.results ?? null}
            rowKey={(row) => row.code}
            loading={list.loading}
            error={list.error}
            onRetry={list.reload}
            empty={empty}
          />
          <Pagination page={page} totalPages={totalPages} onChange={setPage} />
        </>
      )}
    </div>
  )
}
