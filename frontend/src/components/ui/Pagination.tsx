import { Button } from './Button'

// Các số trang hiển thị: đầu, cuối, quanh trang hiện tại; khoảng trống thay bằng "…"
function pageItems(page: number, totalPages: number): (number | 'gap')[] {
  const pages = new Set([1, totalPages, page - 1, page, page + 1])
  const sorted = [...pages].filter((p) => p >= 1 && p <= totalPages).sort((a, b) => a - b)
  const items: (number | 'gap')[] = []
  sorted.forEach((p, i) => {
    if (i > 0 && p - sorted[i - 1] > 1) items.push('gap')
    items.push(p)
  })
  return items
}

// Phân trang: máy tính hiện số trang; điện thoại chỉ Trước – "Trang 2/7" – Sau
export function Pagination({
  page,
  totalPages,
  onChange,
}: {
  page: number
  totalPages: number
  onChange: (page: number) => void
}) {
  if (totalPages <= 1) return null
  return (
    <nav aria-label="Phân trang" className="flex items-center justify-center gap-1 sm:gap-2">
      <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => onChange(page - 1)}>
        Trước
      </Button>
      <span className="px-2 text-sm text-text-muted sm:hidden">
        Trang {page}/{totalPages}
      </span>
      <ul className="hidden items-center gap-1 sm:flex">
        {pageItems(page, totalPages).map((item, i) =>
          item === 'gap' ? (
            <li key={`gap-${i}`} aria-hidden="true" className="px-1 text-text-muted">
              …
            </li>
          ) : (
            <li key={item}>
              <Button
                variant={item === page ? 'primary' : 'ghost'}
                size="sm"
                aria-current={item === page ? 'page' : undefined}
                aria-label={`Trang ${item}`}
                onClick={() => item !== page && onChange(item)}
                className="min-w-9"
              >
                {item}
              </Button>
            </li>
          ),
        )}
      </ul>
      <Button variant="secondary" size="sm" disabled={page >= totalPages} onClick={() => onChange(page + 1)}>
        Sau
      </Button>
    </nav>
  )
}
