import { render } from '@testing-library/react'
import { AxiosError, AxiosHeaders, type AxiosResponse } from 'axios'
import { StrictMode } from 'react'
import { createMemoryRouter, RouterProvider, type RouteObject } from 'react-router'
import { AppProviders } from '../AppProviders'
import { routes as appRoutes } from '../router'
import type { Paginated } from '../types/api'
import type { Role, User } from '../types/auth'
import type { CartLine } from '../types/cart'
import type { BookDetail, BookSummary } from '../types/catalog'
import type { OrderDetail, OrderItem } from '../types/order'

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

// Dòng giỏ hàng trên server (03-api.md mục 5)
export function makeCartLine(book: Partial<BookSummary> = {}, overrides: Partial<CartLine> = {}): CartLine {
  const full = makeBook(book)
  const quantity = overrides.quantity ?? 1
  return {
    book: full,
    quantity,
    line_total: full.price * quantity,
    is_available: true,
    stock: full.stock,
    ...overrides,
  }
}

export function makeOrderItem(overrides: Partial<OrderItem> = {}): OrderItem {
  return {
    book_id: 5,
    book_title: 'Đắc Nhân Tâm',
    unit_price: 86000,
    quantity: 2,
    line_total: 172000,
    book_slug: 'dac-nhan-tam',
    cover_image: null,
    ...overrides,
  }
}

// Chi tiết đơn hàng (03-api.md mục 7)
export function makeOrder(overrides: Partial<OrderDetail> = {}): OrderDetail {
  return {
    code: 'DH20270115000123',
    status: 'pending',
    recipient_name: 'Nguyễn An',
    recipient_phone: '0912345678',
    shipping_address: '12 Trần Phú, Hà Đông, Hà Nội',
    note: '',
    payment_method: 'COD',
    subtotal: 172000,
    shipping_fee: 30000,
    total_amount: 202000,
    created_at: '2027-01-15T07:30:00Z',
    completed_at: null,
    cancelled_at: null,
    items: [makeOrderItem()],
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
