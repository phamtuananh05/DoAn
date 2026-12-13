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

export interface LoginResponse {
  access: string
  user: User
}

export interface RefreshResponse {
  access: string
}
