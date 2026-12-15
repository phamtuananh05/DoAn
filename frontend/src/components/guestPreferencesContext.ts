import { createContext } from 'react'

// Thể loại quan tâm của khách vãng lai (lưu trên trình duyệt, BR13) và trạng thái hộp chọn thể loại
export interface GuestPreferencesValue {
  categoryIds: number[]
  // Đã trả lời hộp chọn lần đầu (chọn hoặc "Bỏ qua"): hộp không tự hiện lại
  answered: boolean
  // Khách mở lại hộp chọn (ví dụ từ khối "Dành cho bạn")
  chooserOpen: boolean
  openChooser: () => void
  closeChooser: () => void
  // Lưu lựa chọn (cả "Bỏ qua" lần đầu là lưu danh sách rỗng), đóng hộp và làm mới gợi ý
  savePreferences: (categoryIds: number[]) => void
}

export const GuestPreferencesContext = createContext<GuestPreferencesValue | null>(null)
