// Từ khóa tìm kiếm và đường dẫn tới kết quả tìm kiếm, dùng chung cho ô tìm kiếm và lịch sử tìm kiếm.

// Khớp giới hạn `q` của /api/search và /api/search/suggestions (03-api.md mục 4)
export const SEARCH_MAX_LENGTH = 100

// Chuẩn hóa: Unicode NFC (bộ gõ có thể sinh chữ có dấu dạng NFD), bỏ khoảng trắng đầu cuối, gộp khoảng trắng.
// "tâm" dạng NFD và NFC thành cùng một từ khóa.
export function normalizeKeyword(keyword: string): string {
  return keyword.normalize('NFC').trim().replace(/\s+/g, ' ')
}

// Trang kết quả tìm kiếm /search (04-goi-y.md mục 8, trạng thái 3 và 4), giữ thể loại đang lọc nếu có
export function searchPath(keyword: string, category?: string): string {
  const path = `/search?q=${encodeURIComponent(normalizeKeyword(keyword))}`
  return category ? `${path}&category=${encodeURIComponent(category)}` : path
}

// Từ khóa đang tìm theo URL hiện tại (rỗng nếu không ở trang kết quả tìm kiếm)
export function keywordFromLocation(pathname: string, searchParams: URLSearchParams): string {
  return pathname === '/search' ? (searchParams.get('q') ?? '') : ''
}
