// Access token CHỈ nằm trong bộ nhớ (03-api.md mục 1.2); không bao giờ ghi vào localStorage.
// Tải lại trang thì mất, ứng dụng gọi refresh lúc khởi động để khôi phục.
let accessToken: string | null = null

export function getAccessToken(): string | null {
  return accessToken
}

export function setAccessToken(token: string): void {
  accessToken = token
}

export function clearAccessToken(): void {
  accessToken = null
}
