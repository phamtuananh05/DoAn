import type { AdminUser, AdminUserListParams } from '../../types/admin'
import type { Paginated } from '../../types/api'
import { apiClient } from '../client'
import { compactParams } from '../params'

// Người dùng ở trang quản trị (03-api.md mục 10.2)

export async function getAdminUsers(params: AdminUserListParams = {}): Promise<Paginated<AdminUser>> {
  const response = await apiClient.get<Paginated<AdminUser>>('/admin/users', { params: compactParams(params) })
  return response.data
}

// Khóa (false) thì người đó bị đăng xuất ngay; tự khóa chính mình trả 400 CANNOT_LOCK_SELF
export async function setAdminUserActive(id: number, isActive: boolean): Promise<AdminUser> {
  const response = await apiClient.patch<AdminUser>(`/admin/users/${id}`, { is_active: isActive })
  return response.data
}
