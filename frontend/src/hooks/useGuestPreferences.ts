import { useContext } from 'react'
import { GuestPreferencesContext, type GuestPreferencesValue } from '../components/guestPreferencesContext'

// Dùng bên trong CustomerLayout (nơi đặt GuestPreferencesProvider)
export function useGuestPreferences(): GuestPreferencesValue {
  const value = useContext(GuestPreferencesContext)
  if (!value) throw new Error('useGuestPreferences phải dùng bên trong GuestPreferencesProvider')
  return value
}
