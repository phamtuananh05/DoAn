import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  CLIENT_CACHE_TTL_MS,
  forgetCachedRecommendations,
  getRecommendationVersion,
  invalidateRecommendations,
  loadWithCache,
  subscribeRecommendationCache,
} from './cache'

afterEach(() => {
  vi.useRealTimers()
})

describe('bộ nhớ đệm gợi ý phía client', () => {
  it('trong thời hạn thì dùng lại kết quả, hết hạn thì gọi lại API', async () => {
    vi.useFakeTimers()
    const load = vi.fn().mockResolvedValue('a')

    expect(await loadWithCache('home', 'user', load)).toBe('a')
    expect(await loadWithCache('home', 'user', load)).toBe('a')
    expect(load).toHaveBeenCalledTimes(1)

    vi.advanceTimersByTime(CLIENT_CACHE_TTL_MS + 1)
    await loadWithCache('home', 'user', load)
    expect(load).toHaveBeenCalledTimes(2)
  })

  it('hai nơi gọi cùng lúc cùng khóa thì chỉ có một request', async () => {
    const load = vi.fn().mockResolvedValue('a')
    const [first, second] = await Promise.all([
      loadWithCache('similar:x', 'shared', load),
      loadWithCache('similar:x', 'shared', load),
    ])
    expect(first).toBe('a')
    expect(second).toBe('a')
    expect(load).toHaveBeenCalledTimes(1)
  })

  it("invalidate('user') chỉ xóa nhóm người dùng; invalidate('all') xóa cả hai nhóm", async () => {
    const home = vi.fn().mockResolvedValue('home')
    const popular = vi.fn().mockResolvedValue('popular')
    await loadWithCache('home', 'user', home)
    await loadWithCache('popular', 'shared', popular)

    invalidateRecommendations('user')
    await loadWithCache('home', 'user', home)
    await loadWithCache('popular', 'shared', popular)
    expect(home).toHaveBeenCalledTimes(2)
    expect(popular).toHaveBeenCalledTimes(1)

    invalidateRecommendations('all')
    await loadWithCache('home', 'user', home)
    await loadWithCache('popular', 'shared', popular)
    expect(home).toHaveBeenCalledTimes(3)
    expect(popular).toHaveBeenCalledTimes(2)
  })

  it('tăng phiên bản đúng nhóm và báo cho nơi đăng ký', () => {
    const listener = vi.fn()
    const unsubscribe = subscribeRecommendationCache(listener)

    invalidateRecommendations('user')
    expect(getRecommendationVersion('user')).toBe(1)
    expect(getRecommendationVersion('shared')).toBe(0)
    invalidateRecommendations('all')
    expect(getRecommendationVersion('user')).toBe(2)
    expect(getRecommendationVersion('shared')).toBe(1)
    expect(listener).toHaveBeenCalledTimes(2)

    unsubscribe()
    invalidateRecommendations('all')
    expect(listener).toHaveBeenCalledTimes(2)
  })

  it('kết quả của request bắt đầu trước khi bị xóa thì không được lưu', async () => {
    let finish: (value: string) => void = () => {}
    const stale = vi.fn(() => new Promise<string>((resolve) => (finish = resolve)))
    const pending = loadWithCache('home', 'user', stale)

    invalidateRecommendations('user')
    finish('cũ')
    expect(await pending).toBe('cũ')

    const fresh = vi.fn().mockResolvedValue('mới')
    expect(await loadWithCache('home', 'user', fresh)).toBe('mới')
    expect(fresh).toHaveBeenCalledTimes(1)
  })

  it('không lưu lỗi: lần sau gọi lại API', async () => {
    const load = vi.fn().mockRejectedValueOnce(new Error('mạng')).mockResolvedValueOnce('a')
    await expect(loadWithCache('cart', 'user', load)).rejects.toThrow('mạng')
    expect(await loadWithCache('cart', 'user', load)).toBe('a')
    expect(load).toHaveBeenCalledTimes(2)
  })

  it('forget chỉ xóa khóa khớp, không đổi phiên bản nhóm, kể cả request đang chạy', async () => {
    const listener = vi.fn()
    subscribeRecommendationCache(listener)
    const empty = vi.fn().mockResolvedValue('empty')
    const home = vi.fn().mockResolvedValue('home')
    await loadWithCache('guest:search-empty:', 'user', empty)
    await loadWithCache('guest:home:', 'user', home)

    let finish: (value: string) => void = () => {}
    const slow = vi.fn(() => new Promise<string>((resolve) => (finish = resolve)))
    const pending = loadWithCache('guest:search-empty:1', 'user', slow)

    forgetCachedRecommendations((key) => key.includes(':search-empty:'))
    finish('cũ')
    await pending

    expect(getRecommendationVersion('user')).toBe(0)
    expect(listener).not.toHaveBeenCalled()
    await loadWithCache('guest:search-empty:', 'user', empty)
    const again = loadWithCache('guest:search-empty:1', 'user', slow)
    finish('mới')
    expect(await again).toBe('mới')
    await loadWithCache('guest:home:', 'user', home)
    expect(empty).toHaveBeenCalledTimes(2)
    expect(slow).toHaveBeenCalledTimes(2)
    expect(home).toHaveBeenCalledTimes(1)
  })
})
