import { useCallback, useState } from 'react'
import { deleteTaxonomy, getTaxonomyList } from '../api/admin/taxonomy'
import { getApiError } from '../api/errors'
import { AdminPageHeader } from '../components/admin/AdminPageHeader'
import { DataTable, type Column } from '../components/admin/DataTable'
import { FilterBar } from '../components/admin/FilterBar'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { ConfirmDialog } from '../components/ui/ConfirmDialog'
import { Pagination } from '../components/ui/Pagination'
import { EmptyState } from '../components/ui/states'
import { useToast } from '../components/ui/toastContext'
import { useAsync } from '../hooks/useAsync'
import { useListParams } from '../hooks/useListParams'
import { errorMessage } from '../lib/apiMessages'
import type { TaxonomyItem, TaxonomyKind } from '../types/admin'
import { TAXONOMY_CONFIGS, taxonomyText } from './taxonomyConfig'
import { TaxonomyFormModal } from './TaxonomyFormModal'

// Kích thước trang mặc định của API (03-api.md mục 1.4)
const PAGE_SIZE = 20
const FILTER_KEYS = ['search'] as const

type FormState = { mode: 'create' } | { mode: 'edit'; item: TaxonomyItem } | null

// Quản lý thể loại (UC19), tác giả (UC20), nhà xuất bản (UC21): cùng một dạng trang
export function TaxonomyAdminPage({ kind }: { kind: TaxonomyKind }) {
  const config = TAXONOMY_CONFIGS[kind]
  const { showToast } = useToast()
  const { page, filters, hasFilters, setFilters, clearFilters, setPage } = useListParams(FILTER_KEYS)
  const search = filters.search
  const load = useCallback(
    () => getTaxonomyList(kind, { search, page: page > 1 ? page : undefined }),
    [kind, search, page],
  )
  const list = useAsync(load)
  const { setData } = list

  const [form, setForm] = useState<FormState>(null)
  const [deleting, setDeleting] = useState<TaxonomyItem | null>(null)
  const [deleteBusy, setDeleteBusy] = useState(false)
  const [deleteError, setDeleteError] = useState('')

  function closeDelete() {
    setDeleting(null)
    setDeleteError('')
  }

  async function handleDelete(item: TaxonomyItem) {
    setDeleteBusy(true)
    setDeleteError('')
    try {
      await deleteTaxonomy(kind, item.id)
      closeDelete()
      showToast(`Đã xóa ${config.noun} "${item.name}"`)
      // Xóa dòng cuối của một trang (không phải trang đầu) thì về trang trước
      if (list.data && list.data.results.length === 1 && page > 1) setPage(page - 1)
      else list.reload()
    } catch (err) {
      const apiError = getApiError(err)
      if (apiError?.code === 'IN_USE') {
        const count = Number(apiError.details.book_count)
        if (Number.isFinite(count)) {
          setDeleteError(`Không thể xóa: còn ${count} sách liên kết (kể cả sách đã ẩn).`)
          // Số sách trên bảng có thể đã cũ: cập nhật theo số server vừa trả
          setData((prev) =>
            prev && {
              ...prev,
              results: prev.results.map((row) => (row.id === item.id ? { ...row, book_count: count } : row)),
            },
          )
        } else {
          setDeleteError(apiError.message)
        }
      } else {
        setDeleteError(errorMessage(err))
        if (apiError?.status === 404) list.reload()
      }
    } finally {
      setDeleteBusy(false)
    }
  }

  const columns: Column<TaxonomyItem>[] = [
    {
      key: 'name',
      header: 'Tên',
      cell: (row) => (
        <div className="flex min-w-40 flex-col">
          <span className="font-medium">{row.name}</span>
          {config.showSlug && 'slug' in row && <span className="text-text-muted">{row.slug}</span>}
        </div>
      ),
    },
    ...(config.textField
      ? [
          {
            key: config.textField.key,
            header: config.textField.label,
            cell: (row: TaxonomyItem) => {
              const text = taxonomyText(row, config.textField?.key ?? 'description')
              return text ? (
                <p className="line-clamp-2 max-w-md min-w-48 whitespace-pre-line text-text-muted">{text}</p>
              ) : (
                <span className="text-text-muted">—</span>
              )
            },
          },
        ]
      : []),
    { key: 'book_count', header: 'Số sách', className: 'text-right', cell: (row) => row.book_count },
    {
      key: 'actions',
      header: <span className="sr-only">Thao tác</span>,
      className: 'text-right',
      cell: (row) => (
        <div className="flex justify-end gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setForm({ mode: 'edit', item: row })}
            aria-label={`Sửa ${row.name}`}
          >
            Sửa
          </Button>
          <Button variant="ghost" size="sm" onClick={() => setDeleting(row)} aria-label={`Xóa ${row.name}`}>
            Xóa
          </Button>
        </div>
      ),
    },
  ]

  const empty = hasFilters ? (
    <EmptyState
      title="Không có kết quả phù hợp"
      description={`Không tìm thấy ${config.noun} nào khớp với "${search}".`}
      action={
        <Button variant="secondary" onClick={clearFilters}>
          Xóa bộ lọc
        </Button>
      }
    />
  ) : (
    <EmptyState
      title={`Chưa có ${config.noun} nào`}
      action={<Button onClick={() => setForm({ mode: 'create' })}>Thêm {config.noun}</Button>}
    />
  )

  const totalPages = list.data ? Math.max(1, Math.ceil(list.data.count / PAGE_SIZE)) : 1

  return (
    <div className="flex flex-col gap-4">
      <AdminPageHeader
        title={config.title}
        description={list.data ? `${list.data.count} ${config.noun}` : undefined}
        actions={<Button onClick={() => setForm({ mode: 'create' })}>Thêm {config.noun}</Button>}
      />
      <FilterBar
        search={search}
        onSearch={(value) => setFilters({ search: value })}
        searchLabel={`Tìm ${config.noun}`}
        searchPlaceholder="Nhập tên, không cần dấu"
        hasFilters={hasFilters}
        onClear={clearFilters}
      />
      <DataTable
        caption={`Danh sách ${config.noun}`}
        columns={columns}
        rows={list.data?.results ?? null}
        rowKey={(row) => row.id}
        loading={list.loading}
        error={list.error}
        onRetry={list.reload}
        empty={empty}
      />
      <Pagination page={page} totalPages={totalPages} onChange={setPage} />

      {form && (
        <TaxonomyFormModal
          config={config}
          item={form.mode === 'edit' ? form.item : null}
          onClose={() => setForm(null)}
          onSaved={() => {
            setForm(null)
            list.reload()
          }}
        />
      )}

      {deleting && (
        <ConfirmDialog
          title={`Xóa ${config.noun}?`}
          description={`"${deleting.name}" sẽ bị xóa vĩnh viễn.`}
          confirmLabel="Xóa"
          cancelLabel="Không xóa"
          loading={deleteBusy}
          loadingText="Đang xóa…"
          onConfirm={() => void handleDelete(deleting)}
          onCancel={closeDelete}
        >
          {deleteError ? (
            <Alert>{deleteError}</Alert>
          ) : (
            <p className="text-sm text-text-muted">Chỉ xóa được khi không còn sách nào thuộc {config.noun} này.</p>
          )}
        </ConfirmDialog>
      )}
    </div>
  )
}
