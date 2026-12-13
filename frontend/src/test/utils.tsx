import { render } from '@testing-library/react'
import { AxiosError, AxiosHeaders, type AxiosResponse } from 'axios'
import { StrictMode } from 'react'
import { createMemoryRouter, RouterProvider, type RouteObject } from 'react-router'
import { AuthProvider } from '../auth/AuthProvider'
import { routes as appRoutes } from '../router'
import type { Role, User } from '../types/auth'

export function makeUser(role: Role = 'customer', overrides: Partial<User> = {}): User {
  return {
    id: role === 'admin' ? 1 : 2,
    email: `${role}@example.com`,
    full_name: role === 'admin' ? 'Quản Trị' : 'Nguyễn An',
    phone: '',
    address: '',
    role,
    date_joined: '2026-01-01T00:00:00Z',
    ...overrides,
  }
}

// Lỗi Axios theo định dạng chung (03-api.md mục 1.5)
export function apiError(status: number, code: string, message = code, details: Record<string, unknown> = {}) {
  const config = { headers: new AxiosHeaders() }
  const response: AxiosResponse = {
    status,
    statusText: '',
    headers: {},
    config,
    data: { error: { code, message, details } },
  }
  return new AxiosError(`HTTP ${status}`, undefined, config, null, response)
}

// Dựng toàn bộ ứng dụng (AuthProvider + router trong bộ nhớ) ở một đường dẫn
export function renderApp(
  path: string,
  options: { strict?: boolean; routes?: RouteObject[] } = {},
) {
  const router = createMemoryRouter(options.routes ?? appRoutes, { initialEntries: [path] })
  const tree = (
    <AuthProvider>
      <RouterProvider router={router} />
    </AuthProvider>
  )
  const result = render(options.strict ? <StrictMode>{tree}</StrictMode> : tree)
  return { ...result, router }
}
