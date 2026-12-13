import { Link, Outlet, useNavigate } from 'react-router'
import { useAuth } from '../hooks/useAuth'

export function CustomerLayout() {
  const { status, user, logout } = useAuth()
  const navigate = useNavigate()

  async function handleLogout() {
    await logout()
    void navigate('/')
  }

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3">
          <Link to="/" className="text-lg font-semibold text-emerald-700">
            Nhà sách
          </Link>
          <nav className="flex items-center gap-3 text-sm sm:gap-4">
            {status === 'guest' && (
              <Link to="/login" className="rounded-md bg-emerald-600 px-3 py-1.5 font-medium text-white hover:bg-emerald-700">
                Đăng nhập
              </Link>
            )}
            {status === 'authenticated' && user && (
              <>
                {user.role === 'admin' && (
                  <Link to="/admin" className="text-slate-700 hover:text-emerald-700">
                    Quản trị
                  </Link>
                )}
                <span className="hidden max-w-[12rem] truncate text-slate-600 sm:inline">{user.full_name}</span>
                <button type="button" onClick={handleLogout} className="text-slate-700 hover:text-red-600">
                  Đăng xuất
                </button>
              </>
            )}
          </nav>
        </div>
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6">
        <Outlet />
      </main>
    </div>
  )
}
