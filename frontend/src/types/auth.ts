// Tài khoản và xác thực (03-api.md mục 2)

export type Role = 'customer' | 'admin'

export interface User {
  id: number
  email: string
  full_name: string
  phone: string
  address: string
  role: Role
  date_joined: string
}

export interface LoginPayload {
  email: string
  password: string
}

export interface RegisterPayload {
  email: string
  password: string
  full_name: string
  // Thể loại quan tâm của khách vãng lai (BR13); id phải tồn tại, nếu không API trả 400
  preferred_category_ids?: number[]
}

// PATCH /api/me: chỉ gửi các trường muốn sửa
export interface ProfileUpdatePayload {
  full_name?: string
  phone?: string
  address?: string
}

export interface ChangePasswordPayload {
  old_password: string
  new_password: string
}

export interface LoginResponse {
  access: string
  user: User
}

export interface RefreshResponse {
  access: string
}
