import { useEffect, useId, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { useAuth } from '../hooks/useAuth'
import { ChevronDownIcon, UserIcon } from './icons'

const ITEM_CLASSES = 'block w-full px-4 py-2.5 text-left text-base text-text hover:bg-surface-muted'

// Menu tài khoản ở header (đã đăng nhập)
export function AccountMenu() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [open, setOpen] = useState(false)
  const menuId = useId()
  const containerRef = useRef<HTMLDivElement>(null)

  // Chuyển trang thì đóng menu
  const [lastPath, setLastPath] = useState(location.pathname)
  if (lastPath !== location.pathname) {
    setLastPath(location.pathname)
    setOpen(false)
  }

  useEffect(() => {
    if (!open) return
    function handlePointerDown(event: PointerEvent) {
      if (!containerRef.current?.contains(event.target as Node)) setOpen(false)
    }
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') setOpen(false)
    }
    document.addEventListener('pointerdown', handlePointerDown)
    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('pointerdown', handlePointerDown)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [open])

  if (!user) return null

  async function handleLogout() {
    setOpen(false)
    await logout()
    void navigate('/')
  }

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={menuId}
        aria-label={`Tài khoản ${user.full_name}`}
        onClick={() => setOpen((v) => !v)}
        className="flex min-h-10 items-center gap-1.5 rounded-control px-2 text-text hover:bg-surface-muted"
      >
        <UserIcon />
        <span className="hidden max-w-[10rem] truncate text-sm font-medium sm:inline">{user.full_name}</span>
        <ChevronDownIcon width={16} height={16} className="text-text-muted" />
      </button>
      {open && (
        <div
          id={menuId}
          role="menu"
          className="absolute right-0 z-40 mt-2 w-56 overflow-hidden rounded-card border border-border bg-surface py-1 shadow-lg"
        >
          <p className="truncate border-b border-border px-4 py-2 text-sm text-text-muted">{user.email}</p>
          <Link role="menuitem" to="/account" className={ITEM_CLASSES}>
            Tài khoản
          </Link>
          {user.role === 'admin' ? (
            <Link role="menuitem" to="/admin" className={ITEM_CLASSES}>
              Trang quản trị
            </Link>
          ) : (
            <>
              <Link role="menuitem" to="/orders" className={ITEM_CLASSES}>
                Đơn hàng của tôi
              </Link>
              <Link role="menuitem" to="/wishlist" className={ITEM_CLASSES}>
                Sách yêu thích
              </Link>
            </>
          )}
          <button role="menuitem" type="button" onClick={handleLogout} className={`${ITEM_CLASSES} text-danger`}>
            Đăng xuất
          </button>
        </div>
      )}
    </div>
  )
}
