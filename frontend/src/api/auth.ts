import type { CategoryBrief } from '../types/catalog'
import type { LoginPayload, LoginResponse, User } from '../types/auth'
import { apiClient, LOGIN_URL, refreshAccessToken } from './client'
import { clearAccessToken, setAccessToken } from './tokenStore'

export async function login(payload: LoginPayload): Promise<LoginResponse> {
  const response = await apiClient.post<LoginResponse>(LOGIN_URL, payload)
  setAccessToken(response.data.access)
  return response.data
}

// Khôi phục phiên bằng cookie refresh token; dùng chung promise với interceptor
export function refreshSession(): Promise<string> {
  return refreshAccessToken()
}

export async function logout(): Promise<void> {
  try {
    await apiClient.post('/auth/logout')
  } finally {
    // Lỗi mạng hay lỗi server thì phía trình duyệt vẫn đăng xuất
    clearAccessToken()
  }
}

export async function getMe(): Promise<User> {
  const response = await apiClient.get<User>('/me')
  return response.data
}

export async function getPreferredCategories(): Promise<CategoryBrief[]> {
  const response = await apiClient.get<CategoryBrief[]>('/me/preferred-categories')
  return response.data
}

export async function putPreferredCategories(categoryIds: number[]): Promise<CategoryBrief[]> {
  const response = await apiClient.put<CategoryBrief[]>('/me/preferred-categories', {
    category_ids: categoryIds,
  })
  return response.data
}
