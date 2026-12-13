import { Link, NavLink, Outlet, useNavigate } from 'react-router'
import { useAuth } from '../hooks/useAuth'

export function AdminLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  async function handleLogout() {
    await logout()
    void navigate('/')
  }

  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `rounded-control px-3 py-2 ${isActive ? 'bg-sidebar-active text-on-sidebar' : 'text-on-sidebar-muted hover:bg-sidebar-active'}`

  return (
    <div className="flex min-h-screen flex-col bg-background text-text md:flex-row">
      <aside className="bg-sidebar text-sm md:w-56 md:shrink-0">
        <div className="flex items-center justify-between px-4 py-3 md:block">
          <Link to="/admin" className="text-lg font-semibold text-on-sidebar">
            Quản trị
          </Link>
          <p className="truncate text-on-sidebar-muted md:mt-1">{user?.full_name}</p>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-2 pb-2 md:flex-col md:pb-4">
          <NavLink to="/admin" end className={linkClass}>
            Tổng quan
          </NavLink>
          <Link to="/" className="rounded-control px-3 py-2 text-on-sidebar-muted hover:bg-sidebar-active">
            Về cửa hàng
          </Link>
          <button
            type="button"
            onClick={handleLogout}
            className="rounded-control px-3 py-2 text-left text-on-sidebar-muted hover:bg-sidebar-active"
          >
            Đăng xuất
          </button>
        </nav>
      </aside>
      <main className="flex-1 p-4 md:p-6">
        <Outlet />
      </main>
    </div>
  )
}
