import { Link, Outlet, useLocation } from 'react-router'
import { useAuth } from '../hooks/useAuth'
import { AccountMenu } from './AccountMenu'
import { CategoryChooser } from './CategoryChooser'
import { BookIcon } from './icons'
import { SearchBox } from './SearchBox'
import { buttonClasses } from './ui/buttonClasses'

// Năm hiển thị ở chân trang, tính một lần khi nạp ứng dụng
const CURRENT_YEAR = new Date().getFullYear()

// Trang xác thực: liên kết Đăng nhập/Đăng ký giữ `next` hiện tại để quay lại đúng chỗ
function authLink(path: '/login' | '/register', pathname: string, search: string): string {
  if (pathname === '/login' || pathname === '/register') return `${path}${search}`
  const current = pathname + search
  return current === '/' ? path : `${path}?next=${encodeURIComponent(current)}`
}

export function CustomerLayout() {
  const { status } = useAuth()
  const { pathname, search } = useLocation()

  return (
    <div className="flex min-h-screen flex-col bg-background text-text">
      <header className="sticky top-0 z-30 border-b border-border bg-surface">
        <div className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-3 md:gap-6">
          <Link to="/" className="flex shrink-0 items-center gap-2 text-lg font-bold text-primary">
            <BookIcon width={24} height={24} />
            <span>Nhà sách</span>
          </Link>
          <SearchBox className="hidden flex-1 md:block" />
          <nav aria-label="Tài khoản" className="ml-auto flex items-center gap-1 sm:gap-2">
            {status === 'guest' && (
              <>
                <Link to={authLink('/login', pathname, search)} className={buttonClasses('ghost', 'sm')}>
                  Đăng nhập
                </Link>
                <Link to={authLink('/register', pathname, search)} className={buttonClasses('primary', 'sm')}>
                  Đăng ký
                </Link>
              </>
            )}
            {status === 'authenticated' && <AccountMenu />}
          </nav>
        </div>
        <div className="px-4 pb-3 md:hidden">
          <SearchBox />
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 md:py-8">
        <Outlet />
      </main>

      <footer className="border-t border-border bg-surface">
        <div className="mx-auto flex max-w-6xl flex-col gap-1 px-4 py-6 text-sm text-text-muted sm:flex-row sm:justify-between">
          <p>© {CURRENT_YEAR} Nhà sách. Sách hay cho mọi nhà.</p>
          <p>Thanh toán khi nhận hàng (COD) trên toàn quốc.</p>
        </div>
      </footer>

      <CategoryChooser />
    </div>
  )
}
