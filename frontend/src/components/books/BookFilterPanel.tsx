import { useEffect, useState, type FormEvent } from 'react'
import { getAuthors } from '../../api/catalog'
import { PRICE_RANGES, type BookFilterKey, type BookFilters } from '../../lib/bookFilters'
import type { AuthorBrief, CategoryBrief, PublisherBrief } from '../../types/catalog'
import { CloseIcon } from '../icons'
import { Button } from '../ui/Button'
import { Checkbox, Select, TextField } from '../ui/fields'

export const AUTHOR_SEARCH_DELAY_MS = 300

export type FilterPatch = Partial<Record<BookFilterKey, string | null>>

const CHIP_CLASSES =
  'inline-flex min-h-9 items-center gap-1 rounded-full border px-3 text-sm transition-colors'

function chipClasses(active: boolean): string {
  return `${CHIP_CLASSES} ${
    active ? 'border-primary bg-primary-soft text-primary' : 'border-border-strong bg-surface text-text hover:bg-surface-muted'
  }`
}

// ---------- Tác giả: ô tìm có gợi ý ----------

function AuthorFilter({
  selectedId,
  selectedName,
  onSelect,
  onClear,
}: {
  selectedId: string | undefined
  selectedName: string
  onSelect: (author: AuthorBrief) => void
  onClear: () => void
}) {
  const [term, setTerm] = useState('')
  // Kết quả gắn với từ khóa đã tìm, để không hiện gợi ý của từ khóa cũ
  const [found, setFound] = useState<{ term: string; authors: AuthorBrief[] } | null>(null)
  const trimmed = term.trim()

  useEffect(() => {
    if (!trimmed) return
    let ignore = false
    // Chờ người dùng ngừng gõ rồi mới gọi API
    const timer = setTimeout(() => {
      getAuthors(trimmed).then(
        (page) => {
          if (!ignore) setFound({ term: trimmed, authors: page.results })
        },
        () => {
          if (!ignore) setFound({ term: trimmed, authors: [] })
        },
      )
    }, AUTHOR_SEARCH_DELAY_MS)
    return () => {
      ignore = true
      clearTimeout(timer)
    }
  }, [trimmed])

  if (selectedId) {
    return (
      <div className="flex flex-col gap-1.5">
        <span className="text-sm font-medium text-text">Tác giả</span>
        <span className={`${chipClasses(true)} w-fit max-w-full pr-1`}>
          <span className="truncate">{selectedName}</span>
          <button
            type="button"
            onClick={onClear}
            aria-label={`Bỏ lọc tác giả ${selectedName}`}
            className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full hover:bg-surface"
          >
            <CloseIcon width={14} height={14} />
          </button>
        </span>
      </div>
    )
  }

  const suggestions = trimmed && found?.term === trimmed ? found.authors : null
  return (
    <div className="flex flex-col gap-1">
      <TextField
        label="Tác giả"
        type="search"
        value={term}
        onChange={(e) => setTerm(e.target.value)}
        placeholder="Nhập tên tác giả…"
        autoComplete="off"
      />
      {suggestions && (
        <div className="rounded-control border border-border bg-surface shadow-sm">
          {suggestions.length === 0 ? (
            <p className="px-3 py-2 text-sm text-text-muted">Không tìm thấy tác giả</p>
          ) : (
            <ul aria-label="Gợi ý tác giả" className="max-h-60 overflow-y-auto py-1">
              {suggestions.map((author) => (
                <li key={author.id}>
                  <button
                    type="button"
                    onClick={() => {
                      onSelect(author)
                      setTerm('')
                    }}
                    className="block w-full px-3 py-2 text-left text-base text-text hover:bg-surface-muted"
                  >
                    {author.name}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}

// ---------- Giá: mốc có sẵn + ô tự nhập ----------

function isPriceInput(value: string): boolean {
  return value === '' || /^\d+$/.test(value)
}

function PriceFilter({
  min,
  max,
  onChange,
}: {
  min: string | undefined
  max: string | undefined
  onChange: (min: string | null, max: string | null) => void
}) {
  const [minInput, setMinInput] = useState(min ?? '')
  const [maxInput, setMaxInput] = useState(max ?? '')
  const [error, setError] = useState('')
  // URL đổi (chọn mốc, xóa bộ lọc, quay lại trang trước) thì ô nhập theo URL
  const urlKey = `${min ?? ''}-${max ?? ''}`
  const [syncedKey, setSyncedKey] = useState(urlKey)
  if (syncedKey !== urlKey) {
    setSyncedKey(urlKey)
    setMinInput(min ?? '')
    setMaxInput(max ?? '')
    setError('')
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const from = minInput.trim()
    const to = maxInput.trim()
    if (!isPriceInput(from) || !isPriceInput(to)) {
      setError('Giá phải là số nguyên không âm.')
      return
    }
    if (from && to && Number(from) > Number(to)) {
      setError('Giá từ phải nhỏ hơn hoặc bằng giá đến.')
      return
    }
    setError('')
    onChange(from || null, to || null)
  }

  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="mb-1.5 text-sm font-medium text-text">Khoảng giá</legend>
      <div className="flex flex-wrap gap-2">
        {PRICE_RANGES.map((range) => {
          const rangeMin = range.min === undefined ? undefined : String(range.min)
          const rangeMax = range.max === undefined ? undefined : String(range.max)
          const active = min === rangeMin && max === rangeMax
          return (
            <button
              key={range.label}
              type="button"
              aria-pressed={active}
              onClick={() => (active ? onChange(null, null) : onChange(rangeMin ?? null, rangeMax ?? null))}
              className={chipClasses(active)}
            >
              {range.label}
            </button>
          )
        })}
      </div>
      <form onSubmit={handleSubmit} className="flex flex-col gap-2" noValidate>
        <div className="grid grid-cols-2 gap-2">
          <TextField
            label="Giá từ"
            inputMode="numeric"
            value={minInput}
            onChange={(e) => setMinInput(e.target.value)}
            placeholder="0"
          />
          <TextField
            label="Giá đến"
            inputMode="numeric"
            value={maxInput}
            onChange={(e) => setMaxInput(e.target.value)}
            placeholder="500000"
          />
        </div>
        {error && <p className="text-sm text-danger">{error}</p>}
        <Button type="submit" variant="secondary" size="sm">
          Áp dụng giá
        </Button>
      </form>
    </fieldset>
  )
}

// ---------- Cả bảng bộ lọc ----------

export function BookFilterPanel({
  filters,
  categories,
  publishers,
  authorName,
  onChange,
  onAuthorPicked,
}: {
  filters: BookFilters
  categories: CategoryBrief[]
  publishers: PublisherBrief[]
  authorName: string
  onChange: (patch: FilterPatch) => void
  onAuthorPicked: (author: AuthorBrief) => void
}) {
  return (
    <div className="flex flex-col gap-5">
      <Select
        label="Thể loại"
        value={filters.category ?? ''}
        onChange={(e) => onChange({ category: e.target.value || null })}
      >
        <option value="">Tất cả thể loại</option>
        {categories.map((category) => (
          <option key={category.id} value={category.slug}>
            {category.name}
          </option>
        ))}
      </Select>
      <AuthorFilter
        selectedId={filters.author}
        selectedName={authorName}
        onSelect={(author) => {
          onAuthorPicked(author)
          onChange({ author: String(author.id) })
        }}
        onClear={() => onChange({ author: null })}
      />
      <Select
        label="Nhà xuất bản"
        value={filters.publisher ?? ''}
        onChange={(e) => onChange({ publisher: e.target.value || null })}
      >
        <option value="">Tất cả nhà xuất bản</option>
        {publishers.map((publisher) => (
          <option key={publisher.id} value={String(publisher.id)}>
            {publisher.name}
          </option>
        ))}
      </Select>
      <PriceFilter
        min={filters.min_price}
        max={filters.max_price}
        onChange={(min, max) => onChange({ min_price: min, max_price: max })}
      />
      <Checkbox
        label="Chỉ sách còn hàng"
        checked={filters.in_stock === 'true'}
        onChange={(e) => onChange({ in_stock: e.target.checked ? 'true' : null })}
      />
    </div>
  )
}
