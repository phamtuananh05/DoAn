import { useContext } from 'react'
import { AuthContext, type AuthContextValue } from '../auth/AuthContext'

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth phải được dùng bên trong AuthProvider')
  return value
}
