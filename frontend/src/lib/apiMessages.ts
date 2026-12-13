import { getApiError } from '../api/errors'

export const NETWORK_ERROR_MESSAGE = 'Không kết nối được máy chủ. Vui lòng thử lại.'

// Thông báo lỗi chung cho người dùng: lỗi mạng, 429 (chờ theo retry_after), còn lại dùng message của server
export function errorMessage(err: unknown): string {
  const apiError = getApiError(err)
  if (!apiError) return NETWORK_ERROR_MESSAGE
  if (apiError.code === 'TOO_MANY_REQUESTS') {
    const retryAfter = apiError.details.retry_after
    return typeof retryAfter === 'number' && retryAfter > 0
      ? `Bạn thử quá nhiều lần. Vui lòng thử lại sau ${Math.ceil(retryAfter)} giây.`
      : 'Bạn thử quá nhiều lần. Vui lòng thử lại sau.'
  }
  return apiError.message
}

// Lỗi theo từng trường của VALIDATION_ERROR: { "email": ["..."] } → { email: "..." }.
// Lỗi không gắn trường nằm ở khóa non_field_errors.
export function fieldErrors(err: unknown): Record<string, string> {
  const apiError = getApiError(err)
  if (!apiError || apiError.code !== 'VALIDATION_ERROR') return {}
  const result: Record<string, string> = {}
  for (const [field, value] of Object.entries(apiError.details)) {
    const first = Array.isArray(value) ? value.find((v) => typeof v === 'string') : value
    if (typeof first === 'string') result[field] = first
  }
  return result
}
