import axios from 'axios'
import type { ApiErrorBody, ApiErrorResponse } from '../types/api'

export interface ApiError extends ApiErrorBody {
  status: number
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

export function isApiErrorResponse(data: unknown): data is ApiErrorResponse {
  if (!isRecord(data) || !isRecord(data.error)) return false
  return typeof data.error.code === 'string' && typeof data.error.message === 'string'
}

// Lấy lỗi theo định dạng chung (03-api.md mục 1.5) từ lỗi Axios; không phải lỗi API thì trả null
export function getApiError(err: unknown): ApiError | null {
  if (!axios.isAxiosError(err) || !err.response) return null
  const { status, data } = err.response
  if (!isApiErrorResponse(data)) return null
  const details = isRecord(data.error.details) ? data.error.details : {}
  return { status, code: data.error.code, message: data.error.message, details }
}
