import {
  useEffect,
  useId,
  useRef,
  useState,
  type FocusEvent,
  type FormEvent,
  type KeyboardEvent,
  type ReactNode,
} from 'react'
import { useLocation, useNavigate, useSearchParams } from 'react-router'
import { useAuth } from '../hooks/useAuth'
import {
  SUGGEST_MIN_LENGTH,
  forgetEmptySearchSuggestions,
  keywordLength,
  useEmptySearchSuggestions,
  useTypingSearchSuggestions,
} from '../hooks/useSearchSuggestions'
import { addSearchHistory, clearSearchHistory, getSearchHistory } from '../lib/guestStorage'
import { describeSource } from '../lib/recommendationSource'
import { SEARCH_MAX_LENGTH, keywordFromLocation, normalizeKeyword, searchPath } from '../lib/searchPath'
import type { BookSummary } from '../types/catalog'
import { BookCover } from './books/BookCover'
import { SearchIcon } from './icons'
import { Skeleton } from './ui/states'

// Số từ khóa gần đây hiện trong hộp gợi ý (04-goi-y.md mục 8, trạng thái 1)
const RECENT_LIMIT = 5

interface SuggestionOption {
  key: string
  // Nội dung hiển thị của mục
  content: ReactNode
  // Tên đọc được (trình đọc màn hình)
  label: string
  action: SuggestionAction
}

// Việc cần làm khi chọn một mục: tìm theo từ khóa hoặc chuyển tới đường dẫn
type SuggestionAction = { type: 'search'; keyword: string } | { type: 'go'; path: string }

interface SuggestionGroup {
  key: string
  title?: string
  description?: string
  // Từ khóa phổ biến hiện dạng chip nằm ngang
  layout: 'list' | 'chips'
  options: SuggestionOption[]
}

function KeywordContent({ keyword }: { keyword: string }) {
  return (
    <span className="flex items-center gap-2">
      <SearchIcon width={16} height={16} className="shrink-0 text-text-muted" />
      <span className="truncate">{keyword}</span>
    </span>
  )
}

function BookContent({ book }: { book: BookSummary }) {
  return (
    <span className="flex items-center gap-3">
      <span className="w-9 shrink-0">
        <BookCover src={book.cover_image} title="" />
      </span>
      <span className="min-w-0">
        <span className="line-clamp-1 font-medium text-text">{book.title}</span>
        {book.authors.length > 0 && (
          <span className="line-clamp-1 text-sm text-text-muted">{book.authors.map((a) => a.name).join(', ')}</span>
        )}
      </span>
    </span>
  )
}

function StatusLine({ children }: { children: ReactNode }) {
  return <p className="px-3 py-2 text-sm text-text-muted">{children}</p>
}

// Bộ gõ đang ghép chữ (bộ gõ tiếng Việt, bàn phím điện thoại): Enter/phím mũi tên thuộc về bộ gõ
function isComposingKey(event: KeyboardEvent<HTMLInputElement>): boolean {
  return event.nativeEvent.isComposing || event.keyCode === 229
}

/**
 * Ô tìm kiếm có gợi ý (04-goi-y.md mục 8):
 * - trạng thái 1 (ô rỗng): tìm kiếm gần đây, từ khóa phổ biến, sách gợi ý;
 * - 1 ký tự: không gọi API;
 * - trạng thái 2 (từ 2 ký tự): sách, tác giả, thể loại, chờ 300 ms sau lần gõ cuối.
 * Gửi tìm kiếm chuyển tới trang kết quả (`searchPath`). Combobox theo ARIA, dùng được bằng bàn phím.
 */
export function SearchBox({ className = '' }: { className?: string }) {
  const navigate = useNavigate()
  const location = useLocation()
  const [searchParams] = useSearchParams()
  const { status, user } = useAuth()
  const baseId = useId()
  const inputId = `${baseId}-input`
  const listId = `${baseId}-list`
  const formRef = useRef<HTMLFormElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const composingRef = useRef(false)

  const currentQuery = keywordFromLocation(location.pathname, searchParams)
  const [value, setValue] = useState(currentQuery)
  const [open, setOpen] = useState(false)
  const [activeKey, setActiveKey] = useState<string | null>(null)
  const [history, setHistory] = useState<string[]>([])
  // Từ khóa trên URL đổi (bấm liên kết, quay lại trang trước) thì ô nhập theo URL
  const [syncedQuery, setSyncedQuery] = useState(currentQuery)
  if (syncedQuery !== currentQuery) {
    setSyncedQuery(currentQuery)
    setValue(currentQuery)
  }
  // Chuyển trang thì đóng hộp gợi ý
  const [syncedKey, setSyncedKey] = useState(location.key)
  if (syncedKey !== location.key) {
    setSyncedKey(location.key)
    setOpen(false)
  }

  const isGuest = status === 'guest'
  const isCustomer = status === 'authenticated' && user?.role === 'customer'
  const length = keywordLength(value)
  const empty = length === 0
  const emptySuggestions = useEmptySearchSuggestions(open && empty)
  const typing = useTypingSearchSuggestions(value, open)

  // Click ra ngoài thì đóng
  useEffect(() => {
    if (!open) return
    function handlePointerDown(event: MouseEvent) {
      if (!formRef.current?.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', handlePointerDown)
    return () => {
      document.removeEventListener('mousedown', handlePointerDown)
    }
  }, [open])

  function close() {
    setOpen(false)
    setActiveKey(null)
  }

  function finish() {
    close()
    inputRef.current?.blur()
  }

  function go(path: string) {
    finish()
    void navigate(path)
  }

  function submitKeyword(raw: string) {
    const keyword = normalizeKeyword(raw)
    if (!keyword) {
      go('/books')
      return
    }
    // Khách vãng lai lưu lịch sử trên trình duyệt; khách hàng có lịch sử trên server (search_logs),
    // quản trị viên không lưu
    if (isGuest) addSearchHistory(keyword)
    else if (isCustomer) forgetEmptySearchSuggestions()
    setValue(keyword)
    go(searchPath(keyword))
  }

  function runAction(action: SuggestionAction) {
    if (action.type === 'search') submitKeyword(action.keyword)
    else go(action.path)
  }

  // Chỉ khách vãng lai có lịch sử trên trình duyệt
  function handleClearHistory() {
    clearSearchHistory()
    setHistory([])
  }

  function keywordOption(group: string, keyword: string): SuggestionOption {
    return {
      key: `${group}:${keyword}`,
      content: <KeywordContent keyword={keyword} />,
      label: keyword,
      action: { type: 'search', keyword },
    }
  }

  function bookOption(group: string, book: BookSummary): SuggestionOption {
    return {
      key: `${group}:book:${book.id}`,
      content: <BookContent book={book} />,
      label: book.title,
      action: { type: 'go', path: `/books/${book.slug}` },
    }
  }

  // ---------- Nội dung hộp gợi ý theo trạng thái ----------
  const groups: SuggestionGroup[] = []
  let message: ReactNode = null
  let recentHeader: { title: string; clearable: boolean } | null = null
  let hasContent = false

  if (empty) {
    const data = emptySuggestions.data
    const recent = isGuest ? history.slice(0, RECENT_LIMIT) : isCustomer ? (data?.recent_keywords ?? []) : []
    if (recent.length > 0) {
      recentHeader = { title: 'Tìm kiếm gần đây', clearable: isGuest }
      groups.push({ key: 'recent', layout: 'list', options: recent.map((k) => keywordOption('recent', k)) })
    }
    if (data) {
      if (data.popular_keywords.length > 0) {
        groups.push({
          key: 'popular',
          title: 'Từ khóa phổ biến',
          layout: 'chips',
          options: data.popular_keywords.map((k) => keywordOption('popular', k)),
        })
      }
      if (data.recommended_books.length > 0) {
        groups.push({
          key: 'for-you',
          title: 'Gợi ý cho bạn',
          description: describeSource(data.recommended_source),
          layout: 'list',
          options: data.recommended_books.map((book) => bookOption('for-you', book)),
        })
      }
    } else if (emptySuggestions.loading && !emptySuggestions.error) {
      message = (
        <div aria-busy="true" aria-label="Đang tải gợi ý" className="flex flex-col gap-2 p-3">
          <Skeleton className="h-4 w-1/3" />
          <Skeleton className="h-8 w-full" />
          <Skeleton className="h-8 w-full" />
        </div>
      )
    }
    // Lỗi (429, mạng): chỉ còn lịch sử của khách vãng lai, không báo lỗi
    hasContent = groups.length > 0 || message !== null
  } else if (length < SUGGEST_MIN_LENGTH) {
    message = <StatusLine>Nhập thêm để tìm</StatusLine>
    hasContent = true
  } else {
    const keyword = normalizeKeyword(value)
    const data = typing.status === 'success' || typing.status === 'loading' ? typing.data : null
    if (data) {
      if (data.books.length > 0) {
        groups.push({
          key: 'books',
          title: 'Sách',
          layout: 'list',
          options: data.books.slice(0, 5).map((book) => bookOption('books', book)),
        })
      }
      if (data.authors.length > 0) {
        groups.push({
          key: 'authors',
          title: 'Tác giả',
          layout: 'list',
          options: data.authors.slice(0, 3).map((author) => ({
            key: `author:${author.id}`,
            content: author.name,
            label: author.name,
            action: { type: 'go', path: `/books?author=${author.id}` },
          })),
        })
      }
      if (data.categories.length > 0) {
        groups.push({
          key: 'categories',
          title: 'Thể loại',
          layout: 'list',
          options: data.categories.slice(0, 3).map((category) => ({
            key: `category:${category.slug}`,
            content: category.name,
            label: category.name,
            action: { type: 'go', path: `/books?category=${encodeURIComponent(category.slug)}` },
          })),
        })
      }
    }
    if (typing.status === 'loading' && !data) message = <StatusLine>Đang tìm…</StatusLine>
    if (typing.status === 'success' && groups.length === 0) message = <StatusLine>Không có gợi ý phù hợp</StatusLine>
    // Luôn có dòng tìm theo từ khóa đang gõ, kể cả khi lỗi (429, mạng)
    groups.push({
      key: 'search',
      layout: 'list',
      options: [
        {
          key: 'search',
          content: <KeywordContent keyword={`Tìm “${keyword}”`} />,
          label: `Tìm “${keyword}”`,
          action: { type: 'search', keyword },
        },
      ],
    })
    hasContent = true
  }

  const showPopup = open && hasContent
  const options = groups.flatMap((group) => group.options)
  const activeIndex = options.findIndex((option) => option.key === activeKey)
  const optionId = (index: number) => `${baseId}-option-${index}`

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    // Enter chốt chữ có dấu của bộ gõ không được gửi tìm kiếm hay chọn gợi ý
    if (isComposingKey(event)) return
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      if (!open) {
        setOpen(true)
        return
      }
      if (options.length === 0) return
      const step = event.key === 'ArrowDown' ? 1 : -1
      const start = activeIndex === -1 ? (step === 1 ? -1 : options.length) : activeIndex
      const next = (start + step + options.length) % options.length
      setActiveKey(options[next].key)
      document.getElementById(optionId(next))?.scrollIntoView?.({ block: 'nearest' })
    } else if (event.key === 'Enter') {
      if (showPopup && activeIndex !== -1) {
        event.preventDefault()
        runAction(options[activeIndex].action)
      }
      // Không chọn mục nào: form tự gửi (handleSubmit)
    } else if (event.key === 'Escape') {
      if (showPopup) {
        // Chặn trình duyệt xóa nội dung ô type="search"
        event.preventDefault()
        close()
      }
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (composingRef.current) return
    submitKeyword(value)
  }

  function handleFocus() {
    if (isGuest) setHistory(getSearchHistory())
    setOpen(true)
  }

  // Focus rời khỏi ô và hộp gợi ý (Tab) thì đóng
  function handleBlur(event: FocusEvent<HTMLFormElement>) {
    if (!formRef.current?.contains(event.relatedTarget as Node | null)) close()
  }

  let optionIndex = 0
  function renderOption(option: SuggestionOption, layout: SuggestionGroup['layout']) {
    const index = optionIndex++
    const active = index === activeIndex
    const base =
      layout === 'chips'
        ? 'inline-flex min-h-9 items-center rounded-full border px-3 text-sm'
        : 'flex min-h-10 items-center px-3 py-1.5 text-sm'
    const tone =
      layout === 'chips'
        ? active
          ? 'border-primary bg-primary-soft text-primary'
          : 'border-border-strong text-text hover:border-primary hover:text-primary'
        : active
          ? 'bg-surface-muted text-text'
          : 'text-text hover:bg-surface-muted'
    return (
      <li
        key={option.key}
        id={optionId(index)}
        role="option"
        aria-selected={active}
        aria-label={option.label}
        // Không để ô nhập mất focus trước khi xử lý click
        onMouseDown={(event) => event.preventDefault()}
        onClick={() => runAction(option.action)}
        onMouseEnter={() => setActiveKey(option.key)}
        className={`cursor-pointer ${base} ${tone}`}
      >
        {option.content}
      </li>
    )
  }

  const recentHeaderId = `${baseId}-group-recent`

  return (
    <form
      ref={formRef}
      role="search"
      onSubmit={handleSubmit}
      onBlur={handleBlur}
      className={`relative ${className}`}
    >
      <label htmlFor={inputId} className="sr-only">
        Tìm sách
      </label>
      <input
        ref={inputRef}
        id={inputId}
        type="search"
        role="combobox"
        aria-expanded={showPopup}
        aria-controls={showPopup ? listId : undefined}
        aria-autocomplete="list"
        aria-activedescendant={showPopup && activeIndex !== -1 ? optionId(activeIndex) : undefined}
        autoComplete="off"
        value={value}
        maxLength={SEARCH_MAX_LENGTH}
        onChange={(e) => {
          setValue(e.target.value)
          setActiveKey(null)
          setOpen(true)
        }}
        onFocus={handleFocus}
        onKeyDown={handleKeyDown}
        onCompositionStart={() => {
          composingRef.current = true
        }}
        onCompositionEnd={() => {
          composingRef.current = false
        }}
        placeholder="Tìm theo tên sách, tác giả…"
        enterKeyHint="search"
        className="w-full rounded-control border border-border-strong bg-surface py-2 pr-11 pl-3 text-base text-text placeholder:text-text-muted focus:border-primary focus:outline-2 focus:outline-primary"
      />
      <button
        type="submit"
        aria-label="Tìm kiếm"
        className="absolute inset-y-0 right-0 flex w-11 items-center justify-center rounded-r-control text-text-muted hover:text-primary"
      >
        <SearchIcon />
      </button>

      {showPopup && (
        <div className="absolute top-full right-0 left-0 z-40 mt-1 max-h-[70vh] overflow-y-auto rounded-card border border-border bg-surface py-2 shadow-lg">
          {recentHeader && (
            <div className="flex items-center justify-between gap-2 px-3 pb-1">
              <span id={recentHeaderId} className="text-xs font-semibold tracking-wide text-text-muted uppercase">
                {recentHeader.title}
              </span>
              {recentHeader.clearable && (
                <button
                  type="button"
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={handleClearHistory}
                  className="min-h-8 rounded-control px-2 text-sm text-primary hover:bg-primary-soft hover:text-primary-hover"
                >
                  Xóa lịch sử
                </button>
              )}
            </div>
          )}
          {message}
          {options.length > 0 && (
            <div id={listId} role="listbox" aria-label="Gợi ý tìm kiếm" className="flex flex-col gap-2">
              {groups.map((group) => {
                const headingId = group.key === 'recent' ? recentHeaderId : `${baseId}-group-${group.key}`
                return (
                  <div
                    key={group.key}
                    role="group"
                    aria-labelledby={group.title || group.key === 'recent' ? headingId : undefined}
                    aria-label={group.title || group.key === 'recent' ? undefined : 'Tìm theo từ khóa'}
                    className={group.key === 'search' && groups.length > 1 ? 'border-t border-border pt-2' : ''}
                  >
                    {group.title && (
                      <div className="px-3 pb-1">
                        <span id={headingId} className="text-xs font-semibold tracking-wide text-text-muted uppercase">
                          {group.title}
                        </span>
                        {group.description && <p className="text-xs text-text-muted">{group.description}</p>}
                      </div>
                    )}
                    <ul role="presentation" className={group.layout === 'chips' ? 'flex flex-wrap gap-2 px-3' : ''}>
                      {group.options.map((option) => renderOption(option, group.layout))}
                    </ul>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}
    </form>
  )
}
