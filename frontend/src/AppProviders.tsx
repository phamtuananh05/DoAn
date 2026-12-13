import type { ReactNode } from 'react'
import { AuthProvider } from './auth/AuthProvider'
import { CartProvider } from './cart/CartProvider'
import { ToastProvider } from './components/ui/ToastProvider'

// Các provider bọc toàn ứng dụng; test dùng chung (src/test/utils.tsx) để giống ứng dụng thật
export function AppProviders({ children }: { children: ReactNode }) {
  return (
    <AuthProvider>
      <CartProvider>
        <ToastProvider>{children}</ToastProvider>
      </CartProvider>
    </AuthProvider>
  )
}
