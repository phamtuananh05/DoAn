import { beforeEach, expect, it, vi } from 'vitest'
import { changePassword } from './auth'
import { apiClient } from './client'
import { clearAccessToken, getAccessToken, setAccessToken } from './tokenStore'

vi.mock('./client', () => ({
  apiClient: { post: vi.fn() },
  LOGIN_URL: '/auth/login',
  refreshAccessToken: vi.fn(),
}))

beforeEach(() => {
  clearAccessToken()
  localStorage.clear()
})

it('đổi mật khẩu: lưu access token mới trong bộ nhớ, không ghi localStorage', async () => {
  setAccessToken('access-cu')
  vi.mocked(apiClient.post).mockResolvedValue({ data: { access: 'access-moi' } })

  await changePassword({ old_password: 'matkhau-cu1', new_password: 'matkhau-moi2' })

  expect(apiClient.post).toHaveBeenCalledWith('/me/change-password', {
    old_password: 'matkhau-cu1',
    new_password: 'matkhau-moi2',
  })
  expect(getAccessToken()).toBe('access-moi')
  expect(localStorage.length).toBe(0)
})

it('đổi mật khẩu lỗi thì giữ access token cũ', async () => {
  setAccessToken('access-cu')
  vi.mocked(apiClient.post).mockRejectedValue(new Error('400'))

  await expect(changePassword({ old_password: 'sai', new_password: 'matkhau-moi2' })).rejects.toThrow()
  expect(getAccessToken()).toBe('access-cu')
})
