import { StarIcon } from '../icons'

const STARS = [1, 2, 3, 4, 5]

// Sao đánh giá (làm tròn tới nửa sao bằng cách tô theo phần trăm) và số lượt đánh giá
export function RatingStars({
  rating,
  count,
  size = 14,
}: {
  rating: number
  // Không truyền thì không hiện "(35)"
  count?: number
  size?: number
}) {
  const label =
    count === undefined
      ? `${rating.toFixed(1)} trên 5 sao`
      : count === 0
        ? 'Chưa có đánh giá'
        : `${rating.toFixed(1)} trên 5 sao, ${count} đánh giá`
  return (
    <span className="inline-flex items-center gap-1" role="img" aria-label={label}>
      <span className="relative inline-flex" aria-hidden="true">
        <span className="flex text-border-strong">
          {STARS.map((n) => (
            <StarIcon key={n} width={size} height={size} />
          ))}
        </span>
        <span
          className="absolute inset-y-0 left-0 flex overflow-hidden text-rating"
          style={{ width: `${Math.max(0, Math.min(5, rating)) * 20}%` }}
        >
          {STARS.map((n) => (
            <StarIcon key={n} width={size} height={size} className="shrink-0" />
          ))}
        </span>
      </span>
      {count !== undefined && (
        <span aria-hidden="true" className="text-sm text-text-muted">
          ({count})
        </span>
      )}
    </span>
  )
}
