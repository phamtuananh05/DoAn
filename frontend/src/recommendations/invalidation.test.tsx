import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, type AxiosAdapter, type AxiosResponse, type InternalAxiosRequestConfig } from 'axios'
import { useCallback } from 'react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { getBook } from '../api/catalog'
import { apiClient } from '../api/client'
import { placeOrder } from '../api/orders'
import { getHomeRecommendations, getPopularRecommendations, getSimilarBooks } from '../api/recommendations'
import { clearAccessToken } from '../api/tokenStore'
import { resetBootstrapSession } from '../auth/bootstrap'
import { RecommendationSection } from '../components/recommendations/RecommendationSection'
import { makeBook, makeBookDetail, makeOrder, makeUser, renderApp } from '../test/utils'

// Đi qua module API thật (gồm phần xóa bộ nhớ đệm sau hành vi), chỉ thay adapter của Axios
const originalAdapter = apiClient.defaults.adapter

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
  return (url: string) => calls.filter((config) => config.url === url).length
}

function Harness() {
  const loadSimilar = useCallback(() => getSimilarBooks('dac-nhan-tam'), [])
  const loadBestseller = useCallback(() => getPopularRecommendations('bestseller'), [])
  const loadHome = useCallback(() => getHomeRecommendations(), [])
  return (
    <div>
      <button type="button" onClick={() => void getBook('nha-gia-kim')}>
        Xem sách
      </button>
      <button
        type="button"
        onClick={() =>
          void placeOrder({
            recipient_name: 'Nguyễn An',
            recipient_phone: '0912345678',
            shipping_address: '12 Trần Phú',
            note: '',
          })
        }
      >
        Đặt hàng
      </button>
      <RecommendationSection headingId="home" title="Dành cho bạn" cacheKey="home" group="user" load={loadHome} />
      <RecommendationSection
        headingId="best"
        title="Bán chạy"
        cacheKey="popular:bestseller"
        group="shared"
        load={loadBestseller}
      />
      <RecommendationSection
        headingId="similar"
        title="Sách tương tự"
        cacheKey="similar:dac-nhan-tam"
        group="shared"
        load={loadSimilar}
      />
    </div>
  )
}

const LIST = { source: 'hybrid', results: [makeBook()] }

beforeEach(() => {
  resetBootstrapSession()
  clearAccessToken()
})

afterEach(() => {
  apiClient.defaults.adapter = originalAdapter
  clearAccessToken()
})

describe('xóa bộ nhớ đệm gợi ý theo hành vi', () => {
  it('xem sách chỉ tải lại khối của người dùng; đặt hàng tải lại mọi khối', async () => {
    const count = mockServer({
      '/auth/refresh': { access: 'token' },
      '/me': makeUser('customer'),
      '/cart': { items: [], subtotal: 0 },
      '/recommendations/home': LIST,
      '/recommendations/popular': { ...LIST, source: 'popularity' },
      '/books/dac-nhan-tam/similar': { ...LIST, source: 'cb' },
      '/books/nha-gia-kim': makeBookDetail({ slug: 'nha-gia-kim' }),
      '/orders': makeOrder(),
    })
    renderApp('/', { routes: [{ path: '/', element: <Harness /> }] })

    await screen.findByRole('region', { name: 'Sách tương tự' })
    await waitFor(() => expect(count('/recommendations/home')).toBe(1))
    expect(count('/recommendations/popular')).toBe(1)
    expect(count('/books/dac-nhan-tam/similar')).toBe(1)

    await userEvent.click(screen.getByRole('button', { name: 'Xem sách' }))
    await waitFor(() => expect(count('/recommendations/home')).toBe(2))
    expect(count('/recommendations/popular')).toBe(1)
    expect(count('/books/dac-nhan-tam/similar')).toBe(1)

    await userEvent.click(screen.getByRole('button', { name: 'Đặt hàng' }))
    await waitFor(() => expect(count('/recommendations/popular')).toBe(2))
    expect(count('/books/dac-nhan-tam/similar')).toBe(2)
    expect(count('/recommendations/home')).toBe(3)
  })

  it('khách vãng lai xem sách không làm tải lại gợi ý', async () => {
    const count = mockServer({
      '/recommendations/home': { ...LIST, source: 'popularity' },
      '/recommendations/popular': { ...LIST, source: 'popularity' },
      '/books/dac-nhan-tam/similar': { ...LIST, source: 'cb' },
      '/books/nha-gia-kim': makeBookDetail({ slug: 'nha-gia-kim' }),
    })
    renderApp('/', { routes: [{ path: '/', element: <Harness /> }] })

    await screen.findByRole('region', { name: 'Dành cho bạn' })
    await userEvent.click(screen.getByRole('button', { name: 'Xem sách' }))
    await waitFor(() => expect(count('/books/nha-gia-kim')).toBe(1))
    expect(count('/recommendations/home')).toBe(1)
  })
})
