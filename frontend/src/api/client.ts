import axios, { type AxiosError } from 'axios'
import type { RefreshResponse } from '../types/auth'
import { emitAuthEvent } from './authEvents'
import { getApiError } from './errors'
import { clearAccessToken, getAccessToken, setAccessToken } from './tokenStore'

declare module 'axios' {
  interface InternalAxiosRequestConfig {
    // Đánh dấu request đã được gửi lại sau khi refresh, để không lặp vô hạn
    _retry?: boolean
  }
}

export const REFRESH_URL = '/auth/refresh'
export const LOGIN_URL = '/auth/login'
const REFRESH_LOCK_NAME = 'bookstore-auth-refresh'

// Mọi lời gọi API đi qua instance này (03-api.md mục 1.2)
export const apiClient = axios.create({
  baseURL: '/api',
  withCredentials: true,
  // Bắt buộc ở /auth/refresh, /auth/logout (chống CSRF); gắn cho mọi request vì cùng nguồn
  headers: { 'X-Requested-With': 'XMLHttpRequest' },
})

apiClient.interceptors.request.use((config) => {
  const token = getAccessToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// Hai tab cùng refresh với một cookie thì lần sau bị từ chối (token cũ đã bị blacklist)
// và server xóa cookie. Khóa Web Locks xếp hàng các lần refresh giữa các tab: tab sau
// chạy khi tab trước xong, lúc đó trình duyệt đã có cookie mới.
function withRefreshLock<T>(task: () => Promise<T>): Promise<T> {
  const locks = typeof navigator !== 'undefined' ? navigator.locks : undefined
  if (!locks) return task()
  return locks.request(REFRESH_LOCK_NAME, task)
}

let refreshPromise: Promise<string> | null = null
let lastReportedFailure: Promise<string> | null = null

// Gọi POST /auth/refresh. Nhiều nơi gọi cùng lúc (nhiều request cùng 401, khởi động hai lần
// dưới StrictMode) thì dùng chung một promise: chỉ có một request refresh.
export function refreshAccessToken(): Promise<string> {
  if (!refreshPromise) {
    refreshPromise = withRefreshLock(async () => {
      const response = await apiClient.post<RefreshResponse>(REFRESH_URL)
      return response.data.access
    })
      .then((token) => {
        setAccessToken(token)
        return token
      })
      .catch((err: unknown) => {
        clearAccessToken()
        throw err
      })
      .finally(() => {
        refreshPromise = null
      })
  }
  return refreshPromise
}

function isUrl(url: string | undefined, target: string): boolean {
  return url === target || url === `/api${target}`
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const apiError = getApiError(error)
    const config = error.config
    if (!apiError || !config) throw error

    // Tài khoản bị khóa ở bất kỳ request nào: xóa token, đăng xuất. Riêng đăng nhập thì
    // người dùng chưa có phiên, form đăng nhập tự hiển thị thông báo.
    if (apiError.status === 403 && apiError.code === 'ACCOUNT_LOCKED') {
      if (!isUrl(config.url, LOGIN_URL)) {
        clearAccessToken()
        emitAuthEvent('accountLocked')
      }
      throw error
    }

    // Chỉ 401 TOKEN_INVALID mới refresh; không refresh cho chính request refresh
    const shouldRefresh =
      apiError.status === 401 &&
      apiError.code === 'TOKEN_INVALID' &&
      !isUrl(config.url, REFRESH_URL) &&
      !config._retry
    if (!shouldRefresh) throw error

    config._retry = true
    const sentAuthorization = config.headers.Authorization
    const current = getAccessToken()
    // Request được gửi bằng token cũ nhưng đã có lần refresh khác hoàn tất: gửi lại luôn
    if (current && sentAuthorization !== `Bearer ${current}`) {
      return apiClient(config)
    }

    const pending = refreshAccessToken()
    try {
      await pending
    } catch (refreshError) {
      // Nhiều request cùng chờ một lần refresh hỏng: chỉ báo hết phiên một lần
      if (getApiError(refreshError)?.code !== 'ACCOUNT_LOCKED' && lastReportedFailure !== pending) {
        lastReportedFailure = pending
        emitAuthEvent('sessionExpired')
      }
      throw error
    }
    return apiClient(config)
  },
)
