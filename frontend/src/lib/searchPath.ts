// Từ khóa tìm kiếm và đường dẫn tới kết quả tìm kiếm, dùng chung cho ô tìm kiếm và lịch sử tìm kiếm.

// Khớp giới hạn `q` của /api/search và /api/search/suggestions (03-api.md mục 4)
export const SEARCH_MAX_LENGTH = 100

// Chuẩn hóa: Unicode NFC (bộ gõ có thể sinh chữ có dấu dạng NFD), bỏ khoảng trắng đầu cuối, gộp khoảng trắng.
// "tâm" dạng NFD và NFC thành cùng một từ khóa.
export function normalizeKeyword(keyword: string): string {
  return keyword.normalize('NFC').trim().replace(/\s+/g, ' ')
}

// Trang kết quả tìm kiếm. Tạm dùng /books?q= cho tới khi có trang /search (B20e chỉ cần đổi hai hàm dưới).
export function searchPath(keyword: string): string {
  return `/books?q=${encodeURIComponent(normalizeKeyword(keyword))}`
}

// Từ khóa đang tìm theo URL hiện tại (rỗng nếu không ở trang kết quả tìm kiếm)
export function keywordFromLocation(pathname: string, searchParams: URLSearchParams): string {
  return pathname === '/books' ? (searchParams.get('q') ?? '') : ''
}
