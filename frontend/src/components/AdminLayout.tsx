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
    `rounded-md px-3 py-2 ${isActive ? 'bg-slate-700 text-white' : 'text-slate-300 hover:bg-slate-800'}`

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 text-slate-900 md:flex-row">
      <aside className="bg-slate-900 text-sm md:w-56 md:shrink-0">
        <div className="flex items-center justify-between px-4 py-3 md:block">
          <Link to="/admin" className="text-lg font-semibold text-white">
            Quản trị
          </Link>
          <p className="truncate text-slate-400 md:mt-1">{user?.full_name}</p>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-2 pb-2 md:flex-col md:pb-4">
          <NavLink to="/admin" end className={linkClass}>
            Tổng quan
          </NavLink>
          <Link to="/" className="rounded-md px-3 py-2 text-slate-300 hover:bg-slate-800">
            Về cửa hàng
          </Link>
          <button
            type="button"
            onClick={handleLogout}
            className="rounded-md px-3 py-2 text-left text-slate-300 hover:bg-slate-800"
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
