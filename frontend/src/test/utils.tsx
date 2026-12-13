import { render } from '@testing-library/react'
import { AxiosError, AxiosHeaders, type AxiosResponse } from 'axios'
import { StrictMode } from 'react'
import { createMemoryRouter, RouterProvider, type RouteObject } from 'react-router'
import { AppProviders } from '../AppProviders'
import { routes as appRoutes } from '../router'
import type { Paginated } from '../types/api'
import type { Role, User } from '../types/auth'
import type { BookDetail, BookSummary } from '../types/catalog'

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

export function makeBook(overrides: Partial<BookSummary> = {}): BookSummary {
  return {
    id: 5,
    slug: 'dac-nhan-tam',
    title: 'Đắc Nhân Tâm',
    authors: [{ id: 2, name: 'Dale Carnegie' }],
    cover_image: null,
    price: 86000,
    stock: 3,
    avg_rating: 4.5,
    rating_count: 2,
    sold_count: 10,
    ...overrides,
  }
}

export function makeBookDetail(overrides: Partial<BookDetail> = {}): BookDetail {
  return {
    ...makeBook(),
    description: 'Cuốn sách về nghệ thuật giao tiếp.',
    publisher: { id: 3, name: 'NXB Tổng hợp TP.HCM' },
    categories: [{ id: 1, name: 'Kỹ năng sống', slug: 'ky-nang-song' }],
    publish_year: 2020,
    pages: 320,
    is_in_wishlist: false,
    can_review: false,
    my_review: null,
    ...overrides,
  }
}

// Kết quả phân trang (03-api.md mục 1.4)
export function paginated<T>(results: T[], count = results.length): Paginated<T> {
  return { count, next: null, previous: null, results }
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

// Dựng toàn bộ ứng dụng (AppProviders + router trong bộ nhớ) ở một đường dẫn
export function renderApp(
  path: string,
  options: { strict?: boolean; routes?: RouteObject[] } = {},
) {
  const router = createMemoryRouter(options.routes ?? appRoutes, { initialEntries: [path] })
  const tree = (
    <AppProviders>
      <RouterProvider router={router} />
    </AppProviders>
  )
  const result = render(options.strict ? <StrictMode>{tree}</StrictMode> : tree)
  return { ...result, router }
}
