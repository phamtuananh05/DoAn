import '@testing-library/jest-dom/vitest'
import { cleanup, configure } from '@testing-library/react'
import { afterEach } from 'vitest'

// Thời gian chờ của findBy/waitFor (mặc định 1 giây): lần dựng đầu của trang tải riêng (React.lazy)
// có thể quá 1 giây khi nhiều file test chạy song song. Chỉ chờ lâu hơn khi cần, test đạt không chậm đi.
configure({ asyncUtilTimeout: 3000 })

// jsdom chưa có window.scrollTo (chỉ in "Not implemented"); các trang danh sách gọi khi đổi trang
window.scrollTo = () => {}

// Dọn DOM và localStorage sau mỗi test để các test độc lập với nhau
afterEach(() => {
  cleanup()
  localStorage.clear()
})
