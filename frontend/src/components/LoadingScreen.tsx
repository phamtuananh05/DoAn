import { Spinner } from './ui/Spinner'

export function LoadingScreen() {
  return (
    <div className="flex min-h-[50vh] items-center justify-center text-primary" role="status">
      <Spinner className="h-8 w-8 border-4" />
      <span className="sr-only">Đang tải…</span>
    </div>
  )
}
