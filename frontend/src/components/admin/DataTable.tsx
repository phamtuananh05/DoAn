import type { ReactNode } from 'react'
import { ErrorState, Skeleton } from '../ui/states'

export interface Column<T> {
  key: string
  header: ReactNode
  cell: (row: T) => ReactNode
  // Lớp thêm cho cả ô tiêu đề và ô dữ liệu (ví dụ căn phải cột số)
  className?: string
}

const SKELETON_ROWS = 5

/**
 * Bảng dữ liệu của trang quản trị. `rows = null` là chưa có dữ liệu: đang tải (khung xám)
 * hoặc lỗi (`ErrorState` + "Thử lại"). Đang tải lại thì giữ dữ liệu cũ, đánh dấu `aria-busy`.
 * Trên điện thoại bảng cuộn ngang trong khung.
 */
export function DataTable<T>({
  columns,
  rows,
  rowKey,
  caption,
  loading = false,
  error,
  onRetry,
  empty,
}: {
  columns: Column<T>[]
  rows: T[] | null
  rowKey: (row: T) => string | number
  // Tên bảng cho trình đọc màn hình
  caption: string
  loading?: boolean
  error?: unknown
  onRetry?: () => void
  // Nội dung khi không có dòng nào (thường là EmptyState)
  empty: ReactNode
}) {
  if (!rows) {
    if (error) return <ErrorState error={error} onRetry={onRetry} />
    return (
      <div aria-busy="true" aria-label={`Đang tải ${caption.toLowerCase()}`} className="flex flex-col gap-2">
        {Array.from({ length: SKELETON_ROWS }, (_, i) => (
          <Skeleton key={i} className="h-12 w-full" />
        ))}
      </div>
    )
  }
  if (rows.length === 0) return <>{empty}</>

  return (
    <div className="overflow-x-auto rounded-card border border-border bg-surface">
      <table aria-busy={loading || undefined} className="w-full border-collapse text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead className="bg-surface-muted text-left text-text-muted">
          <tr>
            {columns.map((column) => (
              <th key={column.key} scope="col" className={`px-4 py-3 font-medium whitespace-nowrap ${column.className ?? ''}`}>
                {column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={rowKey(row)} className="border-t border-border align-top">
              {columns.map((column) => (
                <td key={column.key} className={`px-4 py-3 text-text ${column.className ?? ''}`}>
                  {column.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
