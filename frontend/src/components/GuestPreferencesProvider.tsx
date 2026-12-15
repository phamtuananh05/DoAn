import { useCallback, useMemo, useState, type ReactNode } from 'react'
import { getGuestPreferences, setGuestPreferences, type GuestPreferences } from '../lib/guestStorage'
import { invalidateRecommendations } from '../recommendations/cache'
import { GuestPreferencesContext, type GuestPreferencesValue } from './guestPreferencesContext'

// Giữ thể loại quan tâm của khách vãng lai trong state (đọc localStorage một lần) để hộp chọn
// và khối "Dành cho bạn" cùng thấy lựa chọn mới ngay khi lưu.
export function GuestPreferencesProvider({ children }: { children: ReactNode }) {
  const [preferences, setPreferences] = useState<GuestPreferences>(getGuestPreferences)
  const [chooserOpen, setChooserOpen] = useState(false)

  const openChooser = useCallback(() => setChooserOpen(true), [])
  const closeChooser = useCallback(() => setChooserOpen(false), [])

  const savePreferences = useCallback((categoryIds: number[]) => {
    const next: GuestPreferences = { category_ids: [...new Set(categoryIds)], answered: true }
    // Ghi lỗi (storage bị tắt) vẫn đóng hộp và dùng lựa chọn trong phiên này
    setGuestPreferences(next)
    setPreferences(next)
    setChooserOpen(false)
    invalidateRecommendations('user')
  }, [])

  const value = useMemo<GuestPreferencesValue>(
    () => ({
      categoryIds: preferences.category_ids,
      answered: preferences.answered,
      chooserOpen,
      openChooser,
      closeChooser,
      savePreferences,
    }),
    [preferences, chooserOpen, openChooser, closeChooser, savePreferences],
  )

  return <GuestPreferencesContext.Provider value={value}>{children}</GuestPreferencesContext.Provider>
}
