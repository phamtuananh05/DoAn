import type { CategoryBrief } from '../types/catalog'
import type {
  ChangePasswordPayload,
  LoginPayload,
  LoginResponse,
  ProfileUpdatePayload,
  RefreshResponse,
  RegisterPayload,
  User,
} from '../types/auth'
import { invalidateRecommendations } from '../recommendations/cache'
import { apiClient, LOGIN_URL, refreshAccessToken } from './client'
import { clearAccessToken, setAccessToken } from './tokenStore'

// Đăng ký không cấp token (03-api.md mục 2): trang đăng ký tự gọi login ngay sau đó
export async function register(payload: RegisterPayload): Promise<User> {
  const response = await apiClient.post<User>('/auth/register', payload)
  return response.data
}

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

export async function updateMe(payload: ProfileUpdatePayload): Promise<User> {
  const response = await apiClient.patch<User>('/me', payload)
  return response.data
}

// Server thu hồi các phiên khác, trả access mới và đặt lại cookie refresh token (03-api.md mục 2).
// Access mới chỉ giữ trong bộ nhớ.
export async function changePassword(payload: ChangePasswordPayload): Promise<void> {
  const response = await apiClient.post<RefreshResponse>('/me/change-password', payload)
  setAccessToken(response.data.access)
}

export async function getPreferredCategories(): Promise<CategoryBrief[]> {
  const response = await apiClient.get<CategoryBrief[]>('/me/preferred-categories')
  return response.data
}

export async function putPreferredCategories(categoryIds: number[]): Promise<CategoryBrief[]> {
  const response = await apiClient.put<CategoryBrief[]>('/me/preferred-categories', {
    category_ids: categoryIds,
  })
  invalidateRecommendations('user')
  return response.data
}
