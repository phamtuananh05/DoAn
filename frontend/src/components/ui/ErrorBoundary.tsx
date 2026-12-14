import { Component, type ErrorInfo, type ReactNode } from 'react'

interface ErrorBoundaryProps {
  // Nội dung thay thế khi phần bên trong lỗi lúc hiển thị
  fallback: ReactNode
  // Đổi giá trị này (ví dụ đổi sách đang xem) thì thử hiển thị lại
  resetKey?: unknown
  children: ReactNode
}

interface ErrorBoundaryState {
  failed: boolean
  resetKey: unknown
}

// Giữ lỗi hiển thị của một khối trong phạm vi khối đó, phần còn lại của trang vẫn dùng được
export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { failed: false, resetKey: this.props.resetKey }

  static getDerivedStateFromError(): Partial<ErrorBoundaryState> {
    return { failed: true }
  }

  static getDerivedStateFromProps(props: ErrorBoundaryProps, state: ErrorBoundaryState): Partial<ErrorBoundaryState> | null {
    return props.resetKey !== state.resetKey ? { failed: false, resetKey: props.resetKey } : null
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error('Lỗi hiển thị trong khối', error, info.componentStack)
  }

  render(): ReactNode {
    return this.state.failed ? this.props.fallback : this.props.children
  }
}
