export function LoadingScreen() {
  return (
    <div className="flex min-h-[50vh] items-center justify-center" role="status">
      <span className="h-8 w-8 animate-spin rounded-full border-4 border-slate-200 border-t-emerald-600" />
      <span className="sr-only">Đang tải…</span>
    </div>
  )
}
