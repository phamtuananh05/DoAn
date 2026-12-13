import { Navigate, Outlet, useLocation } from 'react-router'
import { useAuth } from '../hooks/useAuth'
import { loginPathWithNext } from '../lib/redirect'
import { ForbiddenPage } from '../pages/ForbiddenPage'
import { LoadingScreen } from './LoadingScreen'

// Khu /admin/* chỉ cho role = admin
export function RequireAdmin() {
  const { status, user } = useAuth()
  const location = useLocation()
  if (status === 'loading') return <LoadingScreen />
  if (status === 'guest' || !user) {
    return <Navigate to={loginPathWithNext(location.pathname + location.search)} replace />
  }
  if (user.role !== 'admin') return <ForbiddenPage />
  return <Outlet />
}
