import { Link, Outlet, useLocation } from 'react-router'
import { useAuth } from '../hooks/useAuth'
import { AccountMenu } from './AccountMenu'
import { CategoryChooser } from './CategoryChooser'
import { GuestPreferencesProvider } from './GuestPreferencesProvider'
import { useCart } from '../hooks/useCart'
import { BookIcon, CartIcon, HeartIcon } from './icons'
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

// Biểu tượng giỏ hàng kèm huy hiệu số đầu sách; tài khoản quản trị không dùng giỏ
function CartLink() {
  const { count } = useCart()
  const label = count > 0 ? `Giỏ hàng (${count} sách)` : 'Giỏ hàng'
  return (
    <Link
      to="/cart"
      aria-label={label}
      className="relative flex h-10 w-10 items-center justify-center rounded-control text-text hover:bg-surface-muted"
    >
      <CartIcon width={22} height={22} />
      {count > 0 && (
        <span
          aria-hidden="true"
          className="absolute top-0.5 right-0.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-price px-1 text-xs font-semibold text-on-primary"
        >
          {count > 99 ? '99+' : count}
        </span>
      )}
    </Link>
  )
}

// Sách yêu thích; khách vãng lai bấm vào thì RequireAuth đưa tới trang đăng nhập (BR10).
// Khách vãng lai trên điện thoại không hiện (header còn hai nút Đăng nhập, Đăng ký, tránh tràn ngang).
function WishlistLink({ compactHidden }: { compactHidden: boolean }) {
  return (
    <Link
      to="/wishlist"
      aria-label="Sách yêu thích"
      className={`${compactHidden ? 'hidden sm:flex' : 'flex'} h-10 w-10 items-center justify-center rounded-control text-text hover:bg-surface-muted`}
    >
      <HeartIcon width={22} height={22} />
    </Link>
  )
}

export function CustomerLayout() {
  const { status, user } = useAuth()
  const { pathname, search } = useLocation()

  return (
    <GuestPreferencesProvider>
      <div className="flex min-h-screen flex-col bg-background text-text">
        <header className="sticky top-0 z-30 border-b border-border bg-surface">
          <div className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-3 md:gap-6">
            <Link to="/" className="flex shrink-0 items-center gap-2 text-lg font-bold text-primary">
              <BookIcon width={24} height={24} />
              <span>Nhà sách</span>
            </Link>
            <SearchBox className="hidden flex-1 md:block" />
            <nav aria-label="Tài khoản" className="ml-auto flex items-center gap-1 sm:gap-2">
              {status !== 'loading' && user?.role !== 'admin' && (
                <>
                  <WishlistLink compactHidden={status === 'guest'} />
                  <CartLink />
                </>
              )}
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
    </GuestPreferencesProvider>
  )
}
