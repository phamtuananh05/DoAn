import { useCallback, useEffect, useRef } from 'react'
import { useBlocker, type Blocker } from 'react-router'

export interface UnsavedChangesWarning {
  // Trạng thái chặn của React Router; 'blocked' thì hiện UnsavedChangesDialog
  blocker: Blocker
  // Cho phép lần chuyển trang kế tiếp đi qua (ví dụ vừa thêm sách xong, chuyển sang trang sửa)
  allowNavigation: () => void
}

/**
 * Cảnh báo khi rời trang mà form chưa lưu (`when = true`):
 * - chuyển trang trong ứng dụng → `useBlocker`, trang hiện hộp "Rời trang mà không lưu?";
 * - đóng tab, tải lại trang → `beforeunload` (hộp mặc định của trình duyệt).
 * Trang truyền `when = false` khi đang gửi hoặc vừa lưu xong.
 */
export function useUnsavedChangesWarning(when: boolean): UnsavedChangesWarning {
  // Đọc qua ref: điều hướng ngay sau khi lưu (cùng một lần xử lý) vẫn thấy giá trị mới nhất
  const shouldBlock = useRef(when)
  useEffect(() => {
    shouldBlock.current = when
  }, [when])

  const blocker = useBlocker(
    ({ currentLocation, nextLocation }) =>
      shouldBlock.current &&
      (currentLocation.pathname !== nextLocation.pathname || currentLocation.search !== nextLocation.search),
  )

  useEffect(() => {
    if (!when) return
    function handleBeforeUnload(event: BeforeUnloadEvent) {
      event.preventDefault()
    }
    window.addEventListener('beforeunload', handleBeforeUnload)
    return () => window.removeEventListener('beforeunload', handleBeforeUnload)
  }, [when])

  const allowNavigation = useCallback(() => {
    shouldBlock.current = false
  }, [])

  return { blocker, allowNavigation }
}
