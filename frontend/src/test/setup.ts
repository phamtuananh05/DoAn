import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'

// jsdom chưa có window.scrollTo (chỉ in "Not implemented"); các trang danh sách gọi khi đổi trang
window.scrollTo = () => {}

// Dọn DOM và localStorage sau mỗi test để các test độc lập với nhau
afterEach(() => {
  cleanup()
  localStorage.clear()
})
