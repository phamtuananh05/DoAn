import { useCallback, useEffect, useMemo, useState } from 'react'

export interface AsyncState<T> {
  data: T | null
  error: unknown
  // true cả khi đang chờ `enabled` (ví dụ đang khôi phục phiên)
  loading: boolean
  reload: () => void
  // Sửa dữ liệu đã tải mà không gọi lại API (ví dụ sau khi bật/tắt yêu thích)
  setData: (updater: (prev: T | null) => T | null) => void
}

interface Settled<T> {
  // Lần gọi đã cho ra kết quả này; khác lần gọi hiện tại nghĩa là đang tải
  request: object | null
  data: T | null
  error: unknown
}

/**
 * Gọi `load` khi `load` đổi (bọc bằng useCallback theo tham số) hoặc khi `reload()`.
 * Bỏ kết quả về muộn của lần gọi cũ; trong lúc tải lại vẫn giữ dữ liệu cũ để giao diện không nhảy.
 * Trang cá nhân hóa truyền `enabled: status !== 'loading'` để request đầu tiên đã có token.
 */
export function useAsync<T>(load: () => Promise<T>, options: { enabled?: boolean } = {}): AsyncState<T> {
  const enabled = options.enabled ?? true
  const [reloadToken, setReloadToken] = useState(0)
  // Mỗi lần gọi một đối tượng mới; `reloadToken` chỉ để tạo đối tượng mới khi reload()
  const request = useMemo(() => ({ load, reloadToken }), [load, reloadToken])
  const [settled, setSettled] = useState<Settled<T>>({ request: null, data: null, error: null })

  useEffect(() => {
    if (!enabled) return
    let ignore = false
    // Bọc trong Promise để lỗi ném đồng bộ cũng thành trạng thái lỗi
    Promise.resolve()
      .then(() => request.load())
      .then(
      (data) => {
        if (!ignore) setSettled({ request, data, error: null })
      },
      (error: unknown) => {
        if (!ignore) setSettled({ request, data: null, error })
      },
    )
    return () => {
      ignore = true
    }
  }, [request, enabled])

  const reload = useCallback(() => setReloadToken((n) => n + 1), [])
  const setData = useCallback((updater: (prev: T | null) => T | null) => {
    setSettled((prev) => ({ ...prev, data: updater(prev.data) }))
  }, [])

  const current = settled.request === request
  return {
    data: settled.data,
    error: current ? settled.error : null,
    loading: !enabled || !current,
    reload,
    setData,
  }
}
