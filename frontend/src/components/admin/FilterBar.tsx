import { useId, useState, type FormEvent, type ReactNode } from 'react'
import { SearchIcon } from '../icons'
import { Button } from '../ui/Button'

/**
 * Thanh lọc của trang danh sách quản trị: ô tìm kiếm gửi khi nhấn Enter hoặc nút "Tìm"
 * (không gọi API mỗi lần gõ), các bộ lọc khác truyền qua `children`, nút "Xóa bộ lọc".
 * Không truyền `onSearch` thì không có ô tìm (API không hỗ trợ `?search=`, ví dụ đánh giá).
 */
export function FilterBar({
  search = '',
  onSearch,
  searchLabel = 'Tìm',
  searchPlaceholder,
  hasFilters,
  onClear,
  children,
}: {
  search?: string
  onSearch?: (value: string) => void
  searchLabel?: string
  searchPlaceholder?: string
  hasFilters: boolean
  onClear: () => void
  children?: ReactNode
}) {
  const inputId = useId()
  const [draft, setDraft] = useState(search)
  const [syncedSearch, setSyncedSearch] = useState(search)

  // Giá trị trên URL đổi từ ngoài (xóa bộ lọc, quay lại trang trước): cập nhật ô nhập
  if (search !== syncedSearch) {
    setSyncedSearch(search)
    setDraft(search)
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onSearch?.(draft.trim())
  }

  return (
    <div className="flex flex-col gap-3 rounded-card border border-border bg-surface p-3 sm:flex-row sm:flex-wrap sm:items-end">
      {onSearch && (
        <form role="search" onSubmit={handleSubmit} className="flex min-w-0 flex-1 flex-col gap-1.5 sm:min-w-64">
          <label htmlFor={inputId} className="text-sm font-medium text-text">
            {searchLabel}
          </label>
          <div className="flex gap-2">
            <input
              id={inputId}
              type="search"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder={searchPlaceholder}
              className="min-w-0 flex-1 rounded-control border border-border-strong bg-surface px-3 py-2 text-base text-text placeholder:text-text-muted focus:border-primary focus:outline-2 focus:outline-offset-0 focus:outline-primary"
            />
            <Button type="submit" variant="secondary">
              <SearchIcon width={16} height={16} />
              Tìm
            </Button>
          </div>
        </form>
      )}
      {children}
      {hasFilters && (
        <Button variant="ghost" onClick={onClear}>
          Xóa bộ lọc
        </Button>
      )}
    </div>
  )
}
