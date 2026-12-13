import { useCallback, useMemo } from 'react'
import { useSearchParams } from 'react-router'
import { readPage } from '../lib/bookFilters'

export interface ListParams<K extends string> {
  page: number
  // Giá trị bộ lọc trên URL; không có thì là chuỗi rỗng
  filters: Record<K, string>
  hasFilters: boolean
  // Đổi bộ lọc (chuỗi rỗng = bỏ) thì về trang 1
  setFilters: (patch: Partial<Record<K, string>>) => void
  clearFilters: () => void
  setPage: (page: number) => void
}

/**
 * Trang danh sách quản trị: trang và bộ lọc nằm trên URL (`?page=2&search=...`),
 * nên tải lại trang hay quay lại vẫn giữ đúng chỗ đang xem.
 */
export function useListParams<K extends string>(keys: readonly K[]): ListParams<K> {
  const [searchParams, setSearchParams] = useSearchParams()
  const page = readPage(searchParams)
  const query = searchParams.toString()
  const keyList = keys.join(',')

  const filters = useMemo(() => {
    const params = new URLSearchParams(query)
    const result = {} as Record<K, string>
    for (const key of keyList.split(',') as K[]) result[key] = params.get(key) ?? ''
    return result
  }, [query, keyList])

  const hasFilters = Object.values<string>(filters).some((value) => value !== '')

  const setFilters = useCallback(
    (patch: Partial<Record<K, string>>) => {
      setSearchParams((prev) => {
        const params = new URLSearchParams(prev)
        for (const [key, value] of Object.entries(patch)) {
          if (typeof value === 'string' && value !== '') params.set(key, value)
          else params.delete(key)
        }
        params.delete('page')
        return params
      })
    },
    [setSearchParams],
  )

  const clearFilters = useCallback(() => {
    setSearchParams((prev) => {
      const params = new URLSearchParams(prev)
      for (const key of keyList.split(',')) params.delete(key)
      params.delete('page')
      return params
    })
  }, [setSearchParams, keyList])

  const setPage = useCallback(
    (next: number) => {
      setSearchParams((prev) => {
        const params = new URLSearchParams(prev)
        if (next > 1) params.set('page', String(next))
        else params.delete('page')
        return params
      })
      window.scrollTo({ top: 0 })
    },
    [setSearchParams],
  )

  return { page, filters, hasFilters, setFilters, clearFilters, setPage }
}
