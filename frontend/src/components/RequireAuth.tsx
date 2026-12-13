import { Navigate, Outlet, useLocation } from 'react-router'
import { useAuth } from '../hooks/useAuth'
import { loginPathWithNext } from '../lib/redirect'
import { LoadingScreen } from './LoadingScreen'

// Trang cần đăng nhập (giỏ hàng, đơn hàng... ở B11). Đang khôi phục phiên thì chờ, không chuyển hướng.
export function RequireAuth() {
  const { status } = useAuth()
  const location = useLocation()
  if (status === 'loading') return <LoadingScreen />
  if (status === 'guest') return <Navigate to={loginPathWithNext(location.pathname + location.search)} replace />
  return <Outlet />
}
