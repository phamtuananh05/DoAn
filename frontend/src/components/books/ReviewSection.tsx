import { useCallback, useState, type FormEvent } from 'react'
import { getBookReviews } from '../../api/catalog'
import { createReview, updateReview } from '../../api/reviews'
import { useAsync } from '../../hooks/useAsync'
import { useAuth } from '../../hooks/useAuth'
import { errorMessage, fieldErrors } from '../../lib/apiMessages'
import { formatDate } from '../../lib/format'
import type { BookDetail, MyReview } from '../../types/catalog'
import { StarIcon } from '../icons'
import { Alert } from '../ui/Alert'
import { Button } from '../ui/Button'
import { TextArea } from '../ui/fields'
import { Pagination } from '../ui/Pagination'
import { ErrorState, Skeleton } from '../ui/states'
import { useToast } from '../ui/toastContext'
import { RatingStars } from './RatingStars'

export const COMMENT_MAX_LENGTH = 2000
const REVIEW_PAGE_SIZE = 20
const RATING_VALUES = [1, 2, 3, 4, 5]

// ---------- Form tạo / sửa đánh giá ----------

function ReviewForm({
  slug,
  existing,
  onSaved,
  onCancel,
}: {
  slug: string
  // Có thì sửa (PATCH), không thì tạo mới
  existing: MyReview | null
  onSaved: () => void
  onCancel?: () => void
}) {
  const { showToast } = useToast()
  const [rating, setRating] = useState(existing?.rating ?? 0)
  const [comment, setComment] = useState(existing?.comment ?? '')
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting) return
    if (rating < 1) {
      setErrors({ rating: 'Vui lòng chọn số sao.' })
      return
    }
    if (comment.trim().length > COMMENT_MAX_LENGTH) {
      setErrors({ comment: `Nhận xét tối đa ${COMMENT_MAX_LENGTH} ký tự.` })
      return
    }
    setErrors({})
    setFormError('')
    setSubmitting(true)
    const payload = { rating, comment: comment.trim() }
    try {
      if (existing) await updateReview(existing.id, payload)
      else await createReview(slug, payload)
      showToast(existing ? 'Đã cập nhật đánh giá' : 'Cảm ơn bạn đã đánh giá')
      onSaved()
    } catch (err) {
      const byField = fieldErrors(err)
      setErrors(byField)
      setFormError(byField.non_field_errors ?? (Object.keys(byField).length > 0 ? '' : errorMessage(err)))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-4 rounded-card border border-border bg-surface p-4">
      <h3 className="font-semibold text-text">{existing ? 'Sửa đánh giá của bạn' : 'Viết đánh giá'}</h3>
      {formError && <Alert>{formError}</Alert>}
      <fieldset aria-describedby={errors.rating ? 'review-rating-error' : undefined}>
        <legend className="mb-1.5 text-sm font-medium text-text">Số sao</legend>
        <div className="flex gap-1">
          {RATING_VALUES.map((value) => (
            <label key={value} className="cursor-pointer">
              <input
                type="radio"
                name="rating"
                value={value}
                checked={rating === value}
                onChange={() => setRating(value)}
                className="peer sr-only"
              />
              <span className="sr-only">{value} sao</span>
              <StarIcon
                width={32}
                height={32}
                filled={value <= rating}
                className={`rounded-control peer-focus-visible:outline-2 peer-focus-visible:outline-primary ${
                  value <= rating ? 'text-rating' : 'text-border-strong'
                }`}
              />
            </label>
          ))}
        </div>
        {errors.rating && (
          <p id="review-rating-error" className="mt-1 text-sm text-danger">
            {errors.rating}
          </p>
        )}
      </fieldset>
      <TextArea
        label="Nhận xét (không bắt buộc)"
        rows={4}
        value={comment}
        maxLength={COMMENT_MAX_LENGTH}
        onChange={(e) => setComment(e.target.value)}
        error={errors.comment}
        hint={`${comment.length}/${COMMENT_MAX_LENGTH} ký tự`}
      />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" loading={submitting} loadingText="Đang gửi…">
          {existing ? 'Lưu đánh giá' : 'Gửi đánh giá'}
        </Button>
        {onCancel && (
          <Button variant="ghost" onClick={onCancel} disabled={submitting}>
            Hủy
          </Button>
        )}
      </div>
    </form>
  )
}

// ---------- Đánh giá của tôi ----------

function MyReviewBox({ review, slug, onSaved }: { review: MyReview; slug: string; onSaved: () => void }) {
  const [editing, setEditing] = useState(false)
  if (editing) {
    return (
      <ReviewForm
        slug={slug}
        existing={review}
        onCancel={() => setEditing(false)}
        onSaved={() => {
          setEditing(false)
          onSaved()
        }}
      />
    )
  }
  return (
    <div className="flex flex-col gap-2 rounded-card border border-border bg-surface p-4">
      <div className="flex items-center justify-between gap-2">
        <h3 className="font-semibold text-text">Đánh giá của bạn</h3>
        <Button variant="secondary" size="sm" onClick={() => setEditing(true)}>
          Sửa
        </Button>
      </div>
      {!review.is_visible && (
        <Alert variant="warning">Đánh giá của bạn đang bị ẩn nên người khác không nhìn thấy.</Alert>
      )}
      <RatingStars rating={review.rating} size={16} />
      {review.comment && <p className="whitespace-pre-line text-text">{review.comment}</p>}
      <p className="text-sm text-text-muted">{formatDate(review.updated_at)}</p>
    </div>
  )
}

// ---------- Cả mục đánh giá ----------

export const REVIEW_SECTION_ID = 'danh-gia'

export function ReviewSection({ book, onReviewSaved }: { book: BookDetail; onReviewSaved: () => void }) {
  const { user } = useAuth()
  const [page, setPage] = useState(1)
  const slug = book.slug
  const loadReviews = useCallback(() => getBookReviews(slug, page), [slug, page])
  const reviews = useAsync(loadReviews)
  const isAdmin = user?.role === 'admin'

  function handleSaved() {
    // Tải lại sách (điểm trung bình, my_review) và danh sách đánh giá
    onReviewSaved()
    if (page === 1) reviews.reload()
    else setPage(1)
  }

  const totalPages = reviews.data ? Math.max(1, Math.ceil(reviews.data.count / REVIEW_PAGE_SIZE)) : 1

  return (
    // Đích của liên kết /books/<slug>#danh-gia (nút "Đánh giá" trong đơn hàng);
    // scroll-mt chừa chỗ cho header dính (hai hàng trên điện thoại)
    <section id={REVIEW_SECTION_ID} aria-labelledby="reviews-heading" className="flex scroll-mt-36 flex-col gap-4 md:scroll-mt-24">
      <div className="flex flex-wrap items-center gap-3">
        <h2 id="reviews-heading" className="text-lg font-semibold text-text">
          Đánh giá ({book.rating_count})
        </h2>
        {book.rating_count > 0 && (
          <span className="flex items-center gap-2 text-sm text-text-muted">
            <RatingStars rating={book.avg_rating} size={16} />
            {book.avg_rating.toFixed(1)}/5
          </span>
        )}
      </div>

      {book.my_review ? (
        <MyReviewBox review={book.my_review} slug={slug} onSaved={handleSaved} />
      ) : book.can_review ? (
        <ReviewForm slug={slug} existing={null} onSaved={handleSaved} />
      ) : (
        !isAdmin && (
          <p className="text-sm text-text-muted">
            Bạn có thể đánh giá sách này sau khi nhận được đơn hàng có sách.
          </p>
        )
      )}

      {reviews.error ? (
        <ErrorState error={reviews.error} onRetry={reviews.reload} />
      ) : !reviews.data || reviews.loading ? (
        <div className="flex flex-col gap-3" aria-busy="true" aria-label="Đang tải đánh giá">
          <Skeleton className="h-20 w-full" />
          <Skeleton className="h-20 w-full" />
        </div>
      ) : reviews.data.results.length === 0 ? (
        <p className="rounded-card border border-dashed border-border-strong bg-surface px-4 py-6 text-center text-text-muted">
          Chưa có đánh giá nào
        </p>
      ) : (
        <ul className="flex flex-col divide-y divide-border rounded-card border border-border bg-surface">
          {reviews.data.results.map((review) => (
            <li key={review.id} className="flex flex-col gap-1.5 p-4">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <span className="font-medium text-text">{review.user_name}</span>
                <RatingStars rating={review.rating} />
                <span className="text-sm text-text-muted">{formatDate(review.created_at)}</span>
              </div>
              {review.comment && <p className="whitespace-pre-line break-words text-text">{review.comment}</p>}
            </li>
          ))}
        </ul>
      )}

      {reviews.data && !reviews.loading && <Pagination page={page} totalPages={totalPages} onChange={setPage} />}
    </section>
  )
}
