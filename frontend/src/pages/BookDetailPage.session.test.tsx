import { screen } from '@testing-library/react'
import { AxiosError, AxiosHeaders, type AxiosAdapter, type AxiosResponse, type InternalAxiosRequestConfig } from 'axios'
import { afterEach, beforeEach, expect, it } from 'vitest'
import { apiClient } from '../api/client'
import { clearAccessToken } from '../api/tokenStore'
import { resetBootstrapSession } from '../auth/bootstrap'
import { makeBookDetail, makeUser, paginated, renderApp } from '../test/utils'

// Không mock module API: đi qua interceptor thật, chỉ thay adapter của Axios (server giả)
const originalAdapter = apiClient.defaults.adapter

function authHeader(config: InternalAxiosRequestConfig): string | undefined {
  const value = AxiosHeaders.from(config.headers).get('Authorization')
  return typeof value === 'string' ? value : undefined
}

function mockServer(routes: Record<string, unknown>) {
  const calls: InternalAxiosRequestConfig[] = []
  const adapter: AxiosAdapter = async (config) => {
    calls.push(config)
    const found = config.url !== undefined && config.url in routes
    const response: AxiosResponse = {
      data: found ? routes[config.url!] : { error: { code: 'NOT_FOUND', message: 'NOT_FOUND', details: {} } },
      status: found ? 200 : 404,
      statusText: '',
      headers: {},
      config,
    }
    if (found) return response
    throw new AxiosError('HTTP 404', undefined, config, null, response)
  }
  apiClient.defaults.adapter = adapter
  return calls
}

beforeEach(() => {
  resetBootstrapSession()
  clearAccessToken()
})

afterEach(() => {
  apiClient.defaults.adapter = originalAdapter
  clearAccessToken()
})

it('tải lại trang chi tiết khi đã đăng nhập: request chi tiết sách đầu tiên đã có Authorization', async () => {
  const calls = mockServer({
    '/auth/refresh': { access: 'access-from-cookie' },
    '/me': makeUser('customer'),
    '/books/dac-nhan-tam': makeBookDetail({ is_in_wishlist: true }),
    '/books/dac-nhan-tam/reviews': paginated([]),
    '/books/dac-nhan-tam/similar': { source: 'cb', results: [] },
    '/books/dac-nhan-tam/also-liked': { source: 'cb', results: [] },
    '/cart': { items: [], subtotal: 0 },
  })

  renderApp('/books/dac-nhan-tam')

  // Server trả is_in_wishlist theo người dùng: hiện đúng nghĩa là request đã mang token
  expect(await screen.findByRole('button', { name: 'Đã yêu thích' })).toBeInTheDocument()
  const bookCalls = calls.filter((config) => config.url === '/books/dac-nhan-tam')
  expect(bookCalls).toHaveLength(1)
  expect(authHeader(bookCalls[0])).toBe('Bearer access-from-cookie')
  // Thứ tự: khôi phục phiên trước, chi tiết sách sau
  const urls = calls.map((config) => config.url)
  expect(urls.indexOf('/auth/refresh')).toBeLessThan(urls.indexOf('/books/dac-nhan-tam'))
})
