import type { AdminBook, AdminBookDetail, AdminBookListParams, AdminBookPayload } from '../../types/admin'
import type { Paginated } from '../../types/api'
import { apiClient } from '../client'
import { compactParams } from '../params'

// Sách ở trang quản trị (03-api.md mục 10.1). Không có API xóa sách: chỉ ẩn bằng is_active.

export async function getAdminBooks(params: AdminBookListParams = {}): Promise<Paginated<AdminBook>> {
  const response = await apiClient.get<Paginated<AdminBook>>('/admin/books', { params: compactParams(params) })
  return response.data
}

export async function getAdminBook(id: number): Promise<AdminBookDetail> {
  const response = await apiClient.get<AdminBookDetail>(`/admin/books/${id}`)
  return response.data
}

export async function createAdminBook(payload: AdminBookPayload): Promise<AdminBookDetail> {
  const response = await apiClient.post<AdminBookDetail>('/admin/books', payload)
  return response.data
}

export async function updateAdminBook(id: number, payload: AdminBookPayload): Promise<AdminBookDetail> {
  const response = await apiClient.patch<AdminBookDetail>(`/admin/books/${id}`, payload)
  return response.data
}

// multipart/form-data, trường "file"; ảnh sai trả 400 INVALID_FILE với details.file
export async function uploadBookCover(id: number, file: File): Promise<AdminBookDetail> {
  const form = new FormData()
  form.append('file', file)
  const response = await apiClient.post<AdminBookDetail>(`/admin/books/${id}/cover`, form)
  return response.data
}
