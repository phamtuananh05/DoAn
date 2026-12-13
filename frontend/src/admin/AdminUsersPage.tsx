import { useCallback, useState } from 'react'
import { getAdminUsers, setAdminUserActive } from '../api/admin/users'
import { AdminPageHeader } from '../components/admin/AdminPageHeader'
import { DataTable, type Column } from '../components/admin/DataTable'
import { FilterBar } from '../components/admin/FilterBar'
import { Button } from '../components/ui/Button'
import { ConfirmDialog } from '../components/ui/ConfirmDialog'
import { Select } from '../components/ui/fields'
import { Pagination } from '../components/ui/Pagination'
import { EmptyState } from '../components/ui/states'
import { useToast } from '../components/ui/toastContext'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../hooks/useAuth'
import { useListParams } from '../hooks/useListParams'
import { errorMessage } from '../lib/apiMessages'
import { formatDate } from '../lib/format'
import type { AdminUser } from '../types/admin'
import type { Role } from '../types/auth'

// Kích thước trang mặc định của API (03-api.md mục 1.4)
const PAGE_SIZE = 20
const FILTER_KEYS = ['search', 'role', 'is_active'] as const
const ROLE_LABELS: Record<Role, string> = { customer: 'Khách hàng', admin: 'Quản trị viên' }

function displayName(user: AdminUser): string {
  return user.full_name || user.email
}

// Quản lý người dùng (UC23): lọc, tìm, khóa/mở khóa. Không xóa người dùng, chỉ khóa.
export function AdminUsersPage() {
  const { showToast } = useToast()
  const { user: me } = useAuth()
  const { page, filters, hasFilters, setFilters, clearFilters, setPage } = useListParams(FILTER_KEYS)
  const { search, role, is_active: isActive } = filters
  const load = useCallback(
    () => getAdminUsers({ search, role, is_active: isActive, page: page > 1 ? page : undefined }),
    [search, role, isActive, page],
  )
  const list = useAsync(load)
  const { setData } = list
  const [updatingId, setUpdatingId] = useState<number | null>(null)
  const [lockTarget, setLockTarget] = useState<AdminUser | null>(null)

  async function setActive(target: AdminUser, active: boolean) {
    setUpdatingId(target.id)
    try {
      const updated = await setAdminUserActive(target.id, active)
      setData((prev) => prev && { ...prev, results: prev.results.map((row) => (row.id === target.id ? updated : row)) })
      showToast(active ? `Đã mở khóa ${displayName(updated)}` : `Đã khóa ${displayName(updated)}`)
    } catch (err) {
      // Gồm cả CANNOT_LOCK_SELF (phòng hờ, dòng của mình không có nút khóa)
      showToast(errorMessage(err), 'error')
    } finally {
      setUpdatingId(null)
      setLockTarget(null)
    }
  }

  const columns: Column<AdminUser>[] = [
    { key: 'email', header: 'Email', cell: (row) => <span className="break-all">{row.email}</span> },
    {
      key: 'name',
      header: 'Họ tên',
      cell: (row) => <span className="block min-w-32">{row.full_name || <span className="text-text-muted">—</span>}</span>,
    },
    {
      key: 'phone',
      header: 'Số điện thoại',
      className: 'whitespace-nowrap',
      cell: (row) => row.phone || <span className="text-text-muted">—</span>,
    },
    { key: 'role', header: 'Vai trò', className: 'whitespace-nowrap', cell: (row) => ROLE_LABELS[row.role] },
    {
      key: 'status',
      header: 'Trạng thái',
      cell: (row) =>
        row.is_active ? (
          <span className="inline-flex rounded-full bg-success-soft px-2.5 py-0.5 text-xs font-medium whitespace-nowrap text-success">
            Hoạt động
          </span>
        ) : (
          <span className="inline-flex rounded-full bg-danger-soft px-2.5 py-0.5 text-xs font-medium whitespace-nowrap text-danger">
            Đã khóa
          </span>
        ),
    },
    {
      key: 'joined',
      header: 'Ngày tạo',
      className: 'whitespace-nowrap',
      cell: (row) => formatDate(row.date_joined),
    },
    {
      key: 'actions',
      header: <span className="sr-only">Thao tác</span>,
      className: 'text-right',
      cell: (row) => {
        // Không tự khóa chính mình (CANNOT_LOCK_SELF): dòng của mình không có nút
        if (row.id === me?.id) return <span className="text-text-muted">Bạn</span>
        return row.is_active ? (
          <Button
            variant="ghost"
            size="sm"
            disabled={updatingId !== null}
            onClick={() => setLockTarget(row)}
            aria-label={`Khóa ${row.email}`}
          >
            Khóa
          </Button>
        ) : (
          <Button
            variant="secondary"
            size="sm"
            loading={updatingId === row.id}
            disabled={updatingId !== null && updatingId !== row.id}
            onClick={() => void setActive(row, true)}
            aria-label={`Mở khóa ${row.email}`}
          >
            Mở khóa
          </Button>
        )
      },
    },
  ]

  const empty = hasFilters ? (
    <EmptyState
      title="Không có kết quả phù hợp"
      description="Không có người dùng nào khớp với bộ lọc hiện tại."
      action={
        <Button variant="secondary" onClick={clearFilters}>
          Xóa bộ lọc
        </Button>
      }
    />
  ) : (
    <EmptyState title="Chưa có người dùng nào" />
  )

  const totalPages = list.data ? Math.max(1, Math.ceil(list.data.count / PAGE_SIZE)) : 1

  return (
    <div className="flex flex-col gap-4">
      <AdminPageHeader title="Người dùng" description={list.data ? `${list.data.count} người dùng` : undefined} />
      <FilterBar
        search={search}
        onSearch={(value) => setFilters({ search: value })}
        searchLabel="Tìm người dùng"
        searchPlaceholder="Email, họ tên, số điện thoại"
        hasFilters={hasFilters}
        onClear={clearFilters}
      >
        <div className="sm:w-44">
          <Select label="Vai trò" value={role} onChange={(event) => setFilters({ role: event.target.value })}>
            <option value="">Tất cả</option>
            <option value="customer">{ROLE_LABELS.customer}</option>
            <option value="admin">{ROLE_LABELS.admin}</option>
          </Select>
        </div>
        <div className="sm:w-44">
          <Select
            label="Trạng thái"
            value={isActive}
            onChange={(event) => setFilters({ is_active: event.target.value })}
          >
            <option value="">Tất cả</option>
            <option value="true">Hoạt động</option>
            <option value="false">Đã khóa</option>
          </Select>
        </div>
      </FilterBar>
      <DataTable
        caption="Danh sách người dùng"
        columns={columns}
        rows={list.data?.results ?? null}
        rowKey={(row) => row.id}
        loading={list.loading}
        error={list.error}
        onRetry={list.reload}
        empty={empty}
      />
      <Pagination page={page} totalPages={totalPages} onChange={setPage} />

      {lockTarget && (
        <ConfirmDialog
          title="Khóa tài khoản?"
          description={`${displayName(lockTarget)} (${lockTarget.email}) sẽ bị đăng xuất ngay trên mọi thiết bị và không đăng nhập được cho tới khi được mở khóa.`}
          confirmLabel="Khóa tài khoản"
          cancelLabel="Không khóa"
          loading={updatingId === lockTarget.id}
          loadingText="Đang khóa…"
          onConfirm={() => void setActive(lockTarget, false)}
          onCancel={() => setLockTarget(null)}
        />
      )}
    </div>
  )
}
