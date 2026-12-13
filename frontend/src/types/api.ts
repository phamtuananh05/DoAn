// Định dạng chung của API (03-api.md mục 1.4, 1.5)

export type ApiErrorCode =
  | 'VALIDATION_ERROR'
  | 'EMAIL_EXISTS'
  | 'INVALID_CREDENTIALS'
  | 'WRONG_PASSWORD'
  | 'NOT_AUTHENTICATED'
  | 'TOKEN_INVALID'
  | 'ACCOUNT_LOCKED'
  | 'PERMISSION_DENIED'
  | 'CSRF_HEADER_MISSING'
  | 'NOT_FOUND'
  | 'BOOK_UNAVAILABLE'
  | 'OUT_OF_STOCK'
  | 'CART_EMPTY'
  | 'CANNOT_CANCEL'
  | 'INVALID_STATUS_TRANSITION'
  | 'NOT_PURCHASED'
  | 'ALREADY_REVIEWED'
  | 'IN_USE'
  | 'CANNOT_LOCK_SELF'
  | 'INVALID_FILE'
  | 'TRAINING_RUNNING'
  | 'METHOD_NOT_ALLOWED'
  | 'UNSUPPORTED_MEDIA_TYPE'
  | 'TOO_MANY_REQUESTS'
  | 'INTERNAL_ERROR'

export interface ApiErrorBody {
  // Giữ kiểu string để không vỡ khi backend thêm mã mới; so sánh với ApiErrorCode
  code: ApiErrorCode | (string & {})
  message: string
  details: Record<string, unknown>
}

export interface ApiErrorResponse {
  error: ApiErrorBody
}

export interface Paginated<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}
