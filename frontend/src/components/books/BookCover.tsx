// Ảnh bìa tỉ lệ 2:3; sách chưa có ảnh thì hiện khung màu nhạt kèm tên sách
export function BookCover({
  src,
  title,
  className = '',
  eager = false,
}: {
  src: string | null
  title: string
  className?: string
  // Ảnh chính ở trang chi tiết nạp ngay; ảnh trong danh sách nạp khi cuộn tới
  eager?: boolean
}) {
  const frame = `aspect-[2/3] w-full overflow-hidden rounded-control ${className}`
  if (!src) {
    return (
      <div className={`${frame} flex items-center justify-center bg-primary-soft p-3`}>
        <span className="line-clamp-4 text-center text-sm font-medium text-primary">{title}</span>
      </div>
    )
  }
  return (
    <div className={`${frame} bg-surface-muted`}>
      <img
        src={src}
        alt={`Bìa sách ${title}`}
        loading={eager ? 'eager' : 'lazy'}
        decoding="async"
        className="h-full w-full object-cover"
      />
    </div>
  )
}
