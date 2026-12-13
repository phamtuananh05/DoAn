import { useState, type FormEvent } from 'react'
import { useLocation, useNavigate, useSearchParams } from 'react-router'
import { SearchIcon } from './icons'

// Ô tìm kiếm đơn giản: chuyển tới /books?q= (GET /api/books?q=). B20 thay bằng ô tìm kiếm 4 trạng thái.
export function SearchBox({ className = '' }: { className?: string }) {
  const navigate = useNavigate()
  const location = useLocation()
  const [searchParams] = useSearchParams()
  const currentQuery = location.pathname === '/books' ? (searchParams.get('q') ?? '') : ''
  const [value, setValue] = useState(currentQuery)
  // Từ khóa trên URL đổi (bấm liên kết, quay lại trang trước) thì ô nhập theo URL
  const [syncedQuery, setSyncedQuery] = useState(currentQuery)
  if (syncedQuery !== currentQuery) {
    setSyncedQuery(currentQuery)
    setValue(currentQuery)
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const keyword = value.trim().replace(/\s+/g, ' ')
    void navigate(keyword ? `/books?q=${encodeURIComponent(keyword)}` : '/books')
  }

  return (
    <form role="search" onSubmit={handleSubmit} className={`relative ${className}`}>
      <label htmlFor="site-search" className="sr-only">
        Tìm sách
      </label>
      <input
        id="site-search"
        type="search"
        value={value}
        onChange={(e) => setValue(e.target.value)}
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
    </form>
  )
}
