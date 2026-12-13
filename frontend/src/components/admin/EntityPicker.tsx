import { useEffect, useId, useState, type KeyboardEvent } from 'react'
import { getTaxonomyList } from '../../api/admin/taxonomy'
import type { EntityOption } from '../../types/admin'
import { CloseIcon } from '../icons'
import { Button } from '../ui/Button'

// Chờ người dùng ngừng gõ rồi mới gọi API gợi ý
const PICKER_DEBOUNCE_MS = 300
const SUGGESTION_LIMIT = 10

type Suggestions =
  | { status: 'idle' }
  | { status: 'loading'; query: string }
  | { status: 'done'; query: string; items: EntityOption[] }
  | { status: 'error'; query: string }

/**
 * Chọn tác giả (`multiple`: nhiều, có thứ tự, nút ↑/↓/×) hoặc nhà xuất bản (một).
 * Gõ tên (không cần dấu) → gợi ý từ `?search=` của API quản trị sau 300 ms.
 */
export function EntityPicker({
  kind,
  label,
  noun,
  selected,
  onChange,
  multiple = false,
  error,
  hint,
}: {
  kind: 'authors' | 'publishers'
  label: string
  // Chữ thường dùng trong câu, ví dụ "tác giả"
  noun: string
  selected: EntityOption[]
  onChange: (next: EntityOption[]) => void
  multiple?: boolean
  error?: string
  hint?: string
}) {
  const inputId = useId()
  const listId = useId()
  const [query, setQuery] = useState('')
  const [suggestions, setSuggestions] = useState<Suggestions>({ status: 'idle' })
  const trimmed = query.trim()

  useEffect(() => {
    if (!trimmed) return
    let ignore = false
    const timer = window.setTimeout(() => {
      setSuggestions({ status: 'loading', query: trimmed })
      getTaxonomyList(kind, { search: trimmed, page_size: SUGGESTION_LIMIT }).then(
        (page) => {
          if (!ignore)
            setSuggestions({
              status: 'done',
              query: trimmed,
              items: page.results.map((item) => ({ id: item.id, name: item.name })),
            })
        },
        () => {
          if (!ignore) setSuggestions({ status: 'error', query: trimmed })
        },
      )
    }, PICKER_DEBOUNCE_MS)
    return () => {
      ignore = true
      window.clearTimeout(timer)
    }
  }, [kind, trimmed])

  // Gợi ý cũ (của từ khóa trước) không hiện khi ô tìm đã đổi
  const current = trimmed && suggestions.status !== 'idle' && suggestions.query === trimmed ? suggestions : null
  const selectedIds = new Set(selected.map((item) => item.id))
  const options = current?.status === 'done' ? current.items.filter((item) => !selectedIds.has(item.id)) : []

  function pick(item: EntityOption) {
    onChange(multiple ? [...selected, item] : [item])
    setQuery('')
    setSuggestions({ status: 'idle' })
  }

  function remove(id: number) {
    onChange(selected.filter((item) => item.id !== id))
  }

  function move(index: number, offset: -1 | 1) {
    const next = [...selected]
    const target = index + offset
    ;[next[index], next[target]] = [next[target], next[index]]
    onChange(next)
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    // Enter trong ô tìm không gửi cả form sách
    if (event.key === 'Enter') {
      event.preventDefault()
      if (options.length > 0) pick(options[0])
    }
    if (event.key === 'Escape') setQuery('')
  }

  const describedBy = error ? `${inputId}-error` : hint ? `${inputId}-hint` : undefined
  // Chọn một (NXB): đã chọn thì gõ tên khác để đổi
  const placeholder =
    !multiple && selected.length > 0 ? `Gõ tên ${noun} khác để đổi` : `Gõ tên ${noun} để tìm`

  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={inputId} className="text-sm font-medium text-text">
        {label}
      </label>

      {selected.length > 0 && (
        <ol aria-label={`${label} đã chọn`} className="flex flex-col gap-1.5">
          {selected.map((item, index) => (
            <li
              key={item.id}
              className="flex items-center gap-2 rounded-control border border-border bg-surface-muted px-3 py-1.5"
            >
              {multiple && <span className="w-5 text-sm text-text-muted">{index + 1}.</span>}
              <span className="min-w-0 flex-1 truncate">{item.name}</span>
              {multiple && (
                <>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => move(index, -1)}
                    disabled={index === 0}
                    aria-label={`Đưa ${item.name} lên`}
                  >
                    ↑
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => move(index, 1)}
                    disabled={index === selected.length - 1}
                    aria-label={`Đưa ${item.name} xuống`}
                  >
                    ↓
                  </Button>
                </>
              )}
              <Button variant="ghost" size="sm" onClick={() => remove(item.id)} aria-label={`Bỏ ${item.name}`}>
                <CloseIcon width={16} height={16} />
              </Button>
            </li>
          ))}
        </ol>
      )}

      <div className="relative">
        <input
          id={inputId}
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          autoComplete="off"
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          aria-controls={current ? listId : undefined}
          className={`w-full rounded-control border bg-surface px-3 py-2 text-base text-text placeholder:text-text-muted focus:outline-2 focus:outline-offset-0 focus:outline-primary ${
            error ? 'border-danger' : 'border-border-strong focus:border-primary'
          }`}
        />
        {current && (
          <div
            id={listId}
            className="absolute inset-x-0 top-full z-10 mt-1 max-h-64 overflow-y-auto rounded-control border border-border bg-surface shadow-lg"
          >
            {current.status === 'loading' && <p className="px-3 py-2 text-sm text-text-muted">Đang tìm…</p>}
            {current.status === 'error' && (
              <p className="px-3 py-2 text-sm text-danger">Không tải được danh sách {noun}. Vui lòng thử lại.</p>
            )}
            {current.status === 'done' && options.length === 0 && (
              <p className="px-3 py-2 text-sm text-text-muted">Không tìm thấy {noun} phù hợp.</p>
            )}
            {options.length > 0 && (
              <ul aria-label={`Gợi ý ${noun}`}>
                {options.map((item) => (
                  <li key={item.id}>
                    <button
                      type="button"
                      onClick={() => pick(item)}
                      className="w-full px-3 py-2 text-left hover:bg-primary-soft focus:bg-primary-soft focus:outline-none"
                    >
                      {item.name}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>

      {hint && !error && (
        <p id={`${inputId}-hint`} className="text-sm text-text-muted">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${inputId}-error`} className="text-sm text-danger">
          {error}
        </p>
      )}
    </div>
  )
}
