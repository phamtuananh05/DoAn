import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// Frontend và API cùng nguồn: Vite chuyển tiếp /api, /media sang backend (03-api.md mục 1.2)
const backendUrl = process.env.VITE_BACKEND_URL ?? 'http://backend:8000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: true,
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': { target: backendUrl, changeOrigin: false },
      '/media': { target: backendUrl, changeOrigin: false },
    },
    // Thư mục gắn từ Windows vào container không phát sự kiện thay đổi file
    watch: { usePolling: true, interval: 300 },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    restoreMocks: true,
  },
})
