// Bỏ tham số rỗng trước khi gửi: undefined, null, chuỗi rỗng không gửi lên server
export function compactParams<T extends object>(params: T): Record<string, string | number | boolean> {
  const result: Record<string, string | number | boolean> = {}
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '') continue
    if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') result[key] = value
  }
  return result
}
