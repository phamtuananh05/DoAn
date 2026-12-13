import {
  AxiosError,
  AxiosHeaders,
  type AxiosAdapter,
  type AxiosResponse,
  type InternalAxiosRequestConfig,
} from 'axios'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { refreshSession } from './auth'
import { onAuthEvent, type AuthEvent } from './authEvents'
import { apiClient } from './client'
import { getApiError } from './errors'
import { clearAccessToken, getAccessToken, setAccessToken } from './tokenStore'

type Reply = { status: number; data?: unknown }
type Handler = (config: InternalAxiosRequestConfig) => Reply | Promise<Reply>

const originalAdapter = apiClient.defaults.adapter

function errorBody(code: string) {
  return { error: { code, message: code, details: {} } }
}

function authHeader(config: InternalAxiosRequestConfig): string | undefined {
  const value = AxiosHeaders.from(config.headers).get('Authorization')
  return typeof value === 'string' ? value : undefined
}

// Adapter giả: ghi lại mọi request và trả lời theo handler (Axios không tự settle với adapter riêng)
function mockServer(handler: Handler) {
  const calls: InternalAxiosRequestConfig[] = []
  const adapter: AxiosAdapter = async (config) => {
    calls.push(config)
    const reply = await handler(config)
    const response: AxiosResponse = {
      data: reply.data ?? null,
      status: reply.status,
      statusText: '',
      headers: {},
      config,
    }
    if (reply.status >= 200 && reply.status < 300) return response
    throw new AxiosError(`HTTP ${reply.status}`, undefined, config, null, response)
  }
  apiClient.defaults.adapter = adapter
  return {
    calls,
    count: (url: string) => calls.filter((config) => config.url === url).length,
  }
}

// Server hợp lệ: chỉ chấp nhận token `valid`; refresh trả token `valid`
function serverWithExpiredToken(options: { refresh?: Reply } = {}) {
  return mockServer((config) => {
    if (config.url === '/auth/refresh') {
      return options.refresh ?? { status: 200, data: { access: 'valid' } }
    }
    if (authHeader(config) === 'Bearer valid') return { status: 200, data: { url: config.url } }
    return { status: 401, data: errorBody('TOKEN_INVALID') }
  })
}

function collectEvents() {
  const events: AuthEvent[] = []
  const unsubscribe = onAuthEvent((event) => events.push(event))
  return { events, unsubscribe }
}

let events: AuthEvent[]
let unsubscribe: () => void

beforeEach(() => {
  clearAccessToken()
  ;({ events, unsubscribe } = collectEvents())
})

afterEach(() => {
  unsubscribe()
  apiClient.defaults.adapter = originalAdapter
})

describe('request interceptor', () => {
  it('gắn Authorization khi có access token trong bộ nhớ', async () => {
    const server = mockServer(() => ({ status: 200 }))
    setAccessToken('abc')
    await apiClient.get('/me')
    expect(authHeader(server.calls[0])).toBe('Bearer abc')
  })

  it('không gắn Authorization khi chưa có token', async () => {
    const server = mockServer(() => ({ status: 200 }))
    await apiClient.get('/books')
    expect(authHeader(server.calls[0])).toBeUndefined()
  })

  it('gửi kèm cookie và header X-Requested-With', async () => {
    const server = mockServer(() => ({ status: 200 }))
    await apiClient.post('/auth/refresh')
    const config = server.calls[0]
    expect(config.withCredentials).toBe(true)
    expect(AxiosHeaders.from(config.headers).get('X-Requested-With')).toBe('XMLHttpRequest')
  })
})

describe('tự refresh khi 401 TOKEN_INVALID', () => {
  it('refresh rồi gửi lại request với token mới', async () => {
    const server = serverWithExpiredToken()
    setAccessToken('expired')

    const response = await apiClient.get('/me')

    expect(response.status).toBe(200)
    expect(server.count('/auth/refresh')).toBe(1)
    expect(server.count('/me')).toBe(2)
    expect(authHeader(server.calls.at(-1)!)).toBe('Bearer valid')
    expect(getAccessToken()).toBe('valid')
    expect(events).toEqual([])
  })

  it('nhiều request cùng nhận 401 thì chỉ refresh một lần', async () => {
    let releaseRefresh: () => void = () => {}
    const refreshGate = new Promise<void>((resolve) => {
      releaseRefresh = resolve
    })
    const server = mockServer(async (config) => {
      if (config.url === '/auth/refresh') {
        await refreshGate
        return { status: 200, data: { access: 'valid' } }
      }
      if (authHeader(config) === 'Bearer valid') return { status: 200, data: { url: config.url } }
      return { status: 401, data: errorBody('TOKEN_INVALID') }
    })
    setAccessToken('expired')

    const requests = Promise.all([apiClient.get('/a'), apiClient.get('/b'), apiClient.get('/c')])
    await vi.waitFor(() => expect(server.count('/auth/refresh')).toBe(1))
    releaseRefresh()
    const responses = await requests

    expect(responses.map((r) => r.data)).toEqual([{ url: '/a' }, { url: '/b' }, { url: '/c' }])
    expect(server.count('/auth/refresh')).toBe(1)
  })

  it('request mang token cũ nhận 401 sau khi đã refresh xong thì gửi lại, không refresh thêm', async () => {
    let sentWithOldToken = false
    const server = mockServer((config) => {
      if (config.url === '/auth/refresh') return { status: 200, data: { access: 'valid' } }
      if (config.url === '/slow' && !sentWithOldToken) {
        sentWithOldToken = true
        // Giả lập: trong lúc request này chờ phản hồi, request khác đã refresh xong
        setAccessToken('valid')
        return { status: 401, data: errorBody('TOKEN_INVALID') }
      }
      return authHeader(config) === 'Bearer valid'
        ? { status: 200 }
        : { status: 401, data: errorBody('TOKEN_INVALID') }
    })
    setAccessToken('expired')

    await apiClient.get('/slow')

    expect(server.count('/auth/refresh')).toBe(0)
    expect(server.count('/slow')).toBe(2)
  })

  it('401 NOT_AUTHENTICATED không gọi refresh', async () => {
    const server = mockServer(() => ({ status: 401, data: errorBody('NOT_AUTHENTICATED') }))

    await expect(apiClient.get('/cart')).rejects.toBeInstanceOf(AxiosError)
    expect(server.count('/auth/refresh')).toBe(0)
    expect(events).toEqual([])
  })

  it('lỗi ở chính /auth/refresh không gọi refresh lồng', async () => {
    const server = mockServer(() => ({ status: 401, data: errorBody('TOKEN_INVALID') }))

    await expect(refreshSession()).rejects.toBeInstanceOf(AxiosError)
    expect(server.count('/auth/refresh')).toBe(1)
    expect(server.calls).toHaveLength(1)
    // Khởi động không có phiên: không báo hết phiên
    expect(events).toEqual([])
  })

  it('request đã gửi lại vẫn nhận 401 thì không refresh lần nữa', async () => {
    const server = mockServer((config) =>
      config.url === '/auth/refresh'
        ? { status: 200, data: { access: 'valid' } }
        : { status: 401, data: errorBody('TOKEN_INVALID') },
    )
    setAccessToken('expired')

    await expect(apiClient.get('/me')).rejects.toBeInstanceOf(AxiosError)
    expect(server.count('/auth/refresh')).toBe(1)
    expect(server.count('/me')).toBe(2)
  })
})

describe('refresh thất bại', () => {
  it('xóa token, báo hết phiên một lần, các request gốc bị từ chối', async () => {
    const server = serverWithExpiredToken({ refresh: { status: 401, data: errorBody('TOKEN_INVALID') } })
    setAccessToken('expired')

    const results = await Promise.allSettled([apiClient.get('/a'), apiClient.get('/b')])

    expect(results.map((r) => r.status)).toEqual(['rejected', 'rejected'])
    const reason = results[0].status === 'rejected' ? results[0].reason : null
    expect(getApiError(reason)?.code).toBe('TOKEN_INVALID')
    expect(server.count('/auth/refresh')).toBe(1)
    expect(getAccessToken()).toBeNull()
    expect(events).toEqual(['sessionExpired'])
  })

  it('refresh trả 403 ACCOUNT_LOCKED thì báo tài khoản bị khóa, không báo hết phiên', async () => {
    serverWithExpiredToken({ refresh: { status: 403, data: errorBody('ACCOUNT_LOCKED') } })
    setAccessToken('expired')

    await expect(apiClient.get('/me')).rejects.toBeInstanceOf(AxiosError)
    expect(getAccessToken()).toBeNull()
    expect(events).toEqual(['accountLocked'])
  })
})

describe('403 ACCOUNT_LOCKED', () => {
  it('ở request bất kỳ: xóa token và báo tài khoản bị khóa', async () => {
    const server = mockServer(() => ({ status: 403, data: errorBody('ACCOUNT_LOCKED') }))
    setAccessToken('still-valid')

    await expect(apiClient.get('/orders')).rejects.toBeInstanceOf(AxiosError)
    expect(getAccessToken()).toBeNull()
    expect(events).toEqual(['accountLocked'])
    expect(server.count('/auth/refresh')).toBe(0)
  })

  it('ở đăng nhập: chỉ trả lỗi cho form, không phát sự kiện', async () => {
    mockServer(() => ({ status: 403, data: errorBody('ACCOUNT_LOCKED') }))

    await expect(apiClient.post('/auth/login', {})).rejects.toBeInstanceOf(AxiosError)
    expect(events).toEqual([])
  })

  it('403 PERMISSION_DENIED không đăng xuất', async () => {
    mockServer(() => ({ status: 403, data: errorBody('PERMISSION_DENIED') }))
    setAccessToken('valid')

    await expect(apiClient.get('/admin/books')).rejects.toBeInstanceOf(AxiosError)
    expect(getAccessToken()).toBe('valid')
    expect(events).toEqual([])
  })
})

describe('refreshSession', () => {
  it('gọi đồng thời hai lần (StrictMode) chỉ gửi một request refresh', async () => {
    const server = mockServer(() => ({ status: 200, data: { access: 'fresh' } }))

    const [a, b] = await Promise.all([refreshSession(), refreshSession()])

    expect(a).toBe('fresh')
    expect(b).toBe('fresh')
    expect(server.count('/auth/refresh')).toBe(1)
    expect(getAccessToken()).toBe('fresh')
  })

  it('không ghi token vào localStorage', async () => {
    mockServer(() => ({ status: 200, data: { access: 'secret-token' } }))
    await refreshSession()
    expect(localStorage.length).toBe(0)
  })
})

describe('getApiError', () => {
  it('trả null với lỗi không theo định dạng chung', () => {
    expect(getApiError(new Error('x'))).toBeNull()
  })
})
