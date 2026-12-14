import '@testing-library/jest-dom/vitest'
import { cleanup, configure } from '@testing-library/react'
import { afterEach } from 'vitest'
import { resetRecommendationCache } from '../recommendations/cache'

// Thời gian chờ của findBy/waitFor (mặc định 1 giây): lần dựng đầu của trang tải riêng (React.lazy)
// có thể quá 1 giây khi nhiều file test chạy song song. Chỉ chờ lâu hơn khi cần, test đạt không chậm đi.
configure({ asyncUtilTimeout: 3000 })

// jsdom chưa có window.scrollTo (chỉ in "Not implemented"); các trang danh sách gọi khi đổi trang
window.scrollTo = () => {}

// Không giả ResizeObserver: jsdom không có nên ResponsiveContainer của Recharts giữ kích thước ban đầu,
// không vẽ biểu đồ và không cảnh báo. Có ResizeObserver thì Recharts đo được 0 và in cảnh báo.
// Test bảng điều khiển chỉ kiểm tra chế độ Bảng, không kiểm tra hình SVG.

// Dọn DOM, localStorage và bộ nhớ đệm gợi ý sau mỗi test để các test độc lập với nhau
afterEach(() => {
  cleanup()
  localStorage.clear()
  resetRecommendationCache()
})
