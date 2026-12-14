import { Suspense } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router'
import { useAuth } from '../hooks/useAuth'
import { LoadingScreen } from './LoadingScreen'

// Các mục của khu quản trị (UC18–UC24, UC26)
const NAV_ITEMS: { to: string; label: string; end?: boolean }[] = [
  { to: '/admin', label: 'Tổng quan', end: true },
  { to: '/admin/books', label: 'Sách' },
  { to: '/admin/categories', label: 'Thể loại' },
  { to: '/admin/authors', label: 'Tác giả' },
  { to: '/admin/publishers', label: 'Nhà xuất bản' },
  { to: '/admin/orders', label: 'Đơn hàng' },
  { to: '/admin/users', label: 'Người dùng' },
  { to: '/admin/reviews', label: 'Đánh giá' },
  { to: '/admin/recommender', label: 'Mô hình gợi ý' },
]

const ITEM_CLASSES = 'rounded-control px-3 py-2 whitespace-nowrap'
const IDLE_CLASSES = 'text-on-sidebar-muted hover:bg-sidebar-active hover:text-on-sidebar'

export function AdminLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  async function handleLogout() {
    await logout()
    void navigate('/')
  }

  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `${ITEM_CLASSES} ${isActive ? 'bg-sidebar-active font-medium text-on-sidebar' : IDLE_CLASSES}`

  return (
    <div className="flex min-h-screen flex-col bg-background text-text md:flex-row">
      <aside className="bg-sidebar text-sm md:sticky md:top-0 md:flex md:h-screen md:w-56 md:shrink-0 md:flex-col">
        <div className="flex items-center justify-between gap-3 px-4 py-3 md:block">
          <Link to="/admin" className="text-lg font-semibold text-on-sidebar">
            Quản trị
          </Link>
          <p className="truncate text-on-sidebar-muted md:mt-1">{user?.full_name}</p>
        </div>
        {/* Điện thoại: một hàng cuộn ngang; máy tính: cột dọc */}
        <nav aria-label="Quản trị" className="flex gap-1 overflow-x-auto px-2 pb-2 md:flex-1 md:flex-col md:pb-4">
          {NAV_ITEMS.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.end} className={linkClass}>
              {item.label}
            </NavLink>
          ))}
          <div className="flex gap-1 border-l border-sidebar-active pl-1 md:mt-auto md:flex-col md:border-t md:border-l-0 md:pt-2 md:pl-0">
            <Link to="/account" className={`${ITEM_CLASSES} ${IDLE_CLASSES}`}>
              Tài khoản
            </Link>
            <Link to="/" className={`${ITEM_CLASSES} ${IDLE_CLASSES}`}>
              Về cửa hàng
            </Link>
            <button type="button" onClick={handleLogout} className={`${ITEM_CLASSES} text-left ${IDLE_CLASSES}`}>
              Đăng xuất
            </button>
          </div>
        </nav>
      </aside>
      <main className="min-w-0 flex-1 p-4 md:p-6">
        {/* Trang quản trị tải riêng (React.lazy): thanh bên vẫn hiện khi chờ */}
        <Suspense fallback={<LoadingScreen />}>
          <Outlet />
        </Suspense>
      </main>
    </div>
  )
}
