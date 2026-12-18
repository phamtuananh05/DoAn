import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router'
import { getBook } from '../api/catalog'
import { getApiError } from '../api/errors'
import { getAlsoLikedBooks, getSimilarBooks } from '../api/recommendations'
import { addToWishlist, removeFromWishlist } from '../api/wishlist'
import { addToCartErrorMessage } from '../cart/cartMessages'
import { BookCover } from '../components/books/BookCover'
import { Price } from '../components/books/Price'
import { QuantityStepper } from '../components/books/QuantityStepper'
import { RatingStars } from '../components/books/RatingStars'
import { RecommendationSection } from '../components/recommendations/RecommendationSection'
import { REVIEW_SECTION_ID, ReviewSection } from '../components/books/ReviewSection'
import { CartIcon, HeartIcon } from '../components/icons'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { ErrorState, Skeleton } from '../components/ui/states'
import { useToast } from '../components/ui/toastContext'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../hooks/useAuth'
import { useCart } from '../hooks/useCart'
import { errorMessage } from '../lib/apiMessages'
import { loginPathWithNext } from '../lib/redirect'
import type { BookDetail } from '../types/catalog'
import type { RecommendationList } from '../types/recommendation'
import { NotFoundPage } from './NotFoundPage'

function DetailSkeleton() {
  return (
    <div aria-busy="true" aria-label="Đang tải sách" className="grid gap-6 md:grid-cols-[280px_1fr] md:gap-10">
      <Skeleton className="mx-auto aspect-[2/3] w-2/3 max-w-xs md:w-full" />
      <div className="flex flex-col gap-3">
        <Skeleton className="h-8 w-3/4" />
        <Skeleton className="h-4 w-1/3" />
        <Skeleton className="h-6 w-1/4" />
        <Skeleton className="h-24 w-full" />
      </div>
    </div>
  )
}

// Phần mua: số lượng, thêm giỏ, yêu thích. Tài khoản quản trị không mua hàng.
function PurchaseBox({
  book,
  onBookChange,
}: {
  book: BookDetail
  onBookChange: (updater: (prev: BookDetail) => BookDetail) => void
}) {
  const { status, user } = useAuth()
  const { addToCart } = useCart()
  const { showToast } = useToast()
  const navigate = useNavigate()
  const location = useLocation()
  const [quantity, setQuantity] = useState(1)
  const [adding, setAdding] = useState(false)
  const [cartError, setCartError] = useState('')
  const [wishlistBusy, setWishlistBusy] = useState(false)

  if (user?.role === 'admin') {
    return <Alert variant="info">Tài khoản quản trị không dùng chức năng mua hàng.</Alert>
  }

  const outOfStock = book.stock <= 0
  const safeQuantity = Math.min(quantity, Math.max(1, book.stock))

  async function handleAddToCart() {
    setAdding(true)
    setCartError('')
    const result = await addToCart(book, safeQuantity)
    setAdding(false)
    if (result.ok) {
      showToast('Đã thêm vào giỏ hàng')
      return
    }
    setCartError(addToCartErrorMessage(result))
    // Server báo tồn kho hiện tại thấp hơn trang đang hiển thị: cập nhật để chặn số lượng đúng
    if (result.reason === 'OUT_OF_STOCK' && result.available !== book.stock) {
      onBookChange((prev) => ({ ...prev, stock: result.available }))
    }
  }

  async function handleWishlist() {
    // BR10: khách vãng lai phải đăng nhập mới dùng được yêu thích
    if (status !== 'authenticated') {
      void navigate(loginPathWithNext(location.pathname + location.search))
      return
    }
    const next = !book.is_in_wishlist
    setWishlistBusy(true)
    onBookChange((prev) => ({ ...prev, is_in_wishlist: next }))
    try {
      if (next) await addToWishlist(book.id)
      else await removeFromWishlist(book.id)
      showToast(next ? 'Đã thêm vào yêu thích' : 'Đã bỏ khỏi yêu thích')
    } catch (err) {
      onBookChange((prev) => ({ ...prev, is_in_wishlist: !next }))
      showToast(errorMessage(err), 'error')
    } finally {
      setWishlistBusy(false)
    }
  }

  return (
    <div className="flex flex-col gap-4 rounded-card border border-border bg-surface p-4">
      <p className={`text-sm font-medium ${outOfStock ? 'text-danger' : 'text-success'}`}>
        {outOfStock ? 'Hết hàng' : `Còn ${book.stock} cuốn`}
      </p>
      {!outOfStock && (
        <QuantityStepper value={safeQuantity} max={book.stock} onChange={setQuantity} disabled={adding} />
      )}
      {cartError && <Alert>{cartError}</Alert>}
      <div className="flex flex-wrap gap-2">
        <Button
          onClick={handleAddToCart}
          disabled={outOfStock || status === 'loading'}
          loading={adding}
          loadingText="Đang thêm…"
          className="flex-1 sm:flex-none"
        >
          <CartIcon />
          Thêm vào giỏ
        </Button>
        <Button
          variant="secondary"
          onClick={handleWishlist}
          disabled={wishlistBusy || status === 'loading'}
          aria-pressed={book.is_in_wishlist}
        >
          <HeartIcon filled={book.is_in_wishlist} className={book.is_in_wishlist ? 'text-price' : ''} />
          {book.is_in_wishlist ? 'Đã yêu thích' : 'Yêu thích'}
        </Button>
      </div>
    </div>
  )
}

// Số khung giữ chỗ khi đang tải một kệ sách (như trang chủ)
const SHELF_SKELETONS = 6

// "Người đọc sách này cũng thích" chỉ hiện khi có kết quả CF; CB/Popularity sẽ lặp khối "Sách tương tự"
const notCollaborative = (list: RecommendationList) => list.source !== 'cf'

// Hai khối gợi ý theo sách đang xem (UC06). Chỉ gắn khi sách đã tải xong (sách 404 không gọi);
// hai khối tải song song, không chặn phần chi tiết.
function BookRecommendations({ slug }: { slug: string }) {
  const loadSimilar = useCallback(() => getSimilarBooks(slug), [slug])
  const loadAlsoLiked = useCallback(() => getAlsoLikedBooks(slug), [slug])
  return (
    <>
      {/* Không hiện câu mô tả nguồn: câu của `cb` nói về "sách bạn quan tâm", không hợp khối theo một cuốn */}
      <RecommendationSection
        headingId="book-similar"
        title={(source) => (source === 'popularity' ? 'Sách bán chạy' : 'Sách tương tự')}
        cacheKey={`similar:${slug}`}
        group="shared"
        load={loadSimilar}
        showSource={false}
        skeletonCount={SHELF_SKELETONS}
      />
      <RecommendationSection
        headingId="book-also-liked"
        title="Người đọc sách này cũng thích"
        cacheKey={`also-liked:${slug}`}
        group="shared"
        load={loadAlsoLiked}
        hideWhen={notCollaborative}
        skeletonCount={SHELF_SKELETONS}
      />
    </>
  )
}

function BookDetailView({ slug }: { slug: string }) {
  const { status } = useAuth()
  const loadBook = useCallback(() => getBook(slug), [slug])
  // Chờ khôi phục phiên xong để request đầu tiên có token (server trả is_in_wishlist, can_review, ghi `view`)
  const book = useAsync(loadBook, { enabled: status !== 'loading' })
  const { setData } = book
  const updateBook = useCallback(
    (updater: (prev: BookDetail) => BookDetail) => setData((prev) => (prev ? updater(prev) : prev)),
    [setData],
  )

  // URL có #danh-gia (từ nút "Đánh giá" trong đơn hàng): cuộn tới khối đánh giá khi sách đã tải xong.
  // Chỉ cuộn một lần, không cuộn lại khi tải lại sách sau lúc gửi đánh giá.
  const { hash } = useLocation()
  const loaded = book.data !== null
  const scrolledRef = useRef(false)
  useEffect(() => {
    if (!loaded || scrolledRef.current || hash !== `#${REVIEW_SECTION_ID}`) return
    scrolledRef.current = true
    document.getElementById(REVIEW_SECTION_ID)?.scrollIntoView?.({ block: 'start' })
  }, [loaded, hash])

  if (!book.data) {
    if (getApiError(book.error)?.status === 404) return <NotFoundPage />
    if (book.error) return <ErrorState error={book.error} onRetry={book.reload} />
    return <DetailSkeleton />
  }

  const data = book.data
  return (
    <div className="flex flex-col gap-10">
      <article className="grid gap-6 md:grid-cols-[280px_1fr] md:gap-10">
        <div className="mx-auto w-2/3 max-w-xs md:w-full">
          <BookCover src={data.cover_image} title={data.title} eager />
        </div>

        <div className="flex min-w-0 flex-col gap-4">
          <div className="flex flex-col gap-2">
            <h1 className="text-xl font-semibold text-text sm:text-2xl">{data.title}</h1>
            {data.authors.length > 0 && (
              <p className="text-text-muted">
                Tác giả:{' '}
                {data.authors.map((author, i) => (
                  <span key={author.id}>
                    {i > 0 && ', '}
                    <Link to={`/books?author=${author.id}`} className="text-primary hover:text-primary-hover">
                      {author.name}
                    </Link>
                  </span>
                ))}
              </p>
            )}
            <RatingStars rating={data.avg_rating} count={data.rating_count} size={16} />
            <Price amount={data.price} className="text-2xl" />
          </div>

          <PurchaseBox book={data} onBookChange={updateBook} />

          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
            <dt className="text-text-muted">Nhà xuất bản</dt>
            <dd className="text-text">{data.publisher.name}</dd>
            {data.publish_year !== null && (
              <>
                <dt className="text-text-muted">Năm xuất bản</dt>
                <dd className="text-text">{data.publish_year}</dd>
              </>
            )}
            {data.pages !== null && (
              <>
                <dt className="text-text-muted">Số trang</dt>
                <dd className="text-text">{data.pages}</dd>
              </>
            )}
            {data.categories.length > 0 && (
              <>
                <dt className="text-text-muted">Thể loại</dt>
                <dd className="flex flex-wrap gap-x-2 gap-y-1">
                  {data.categories.map((category) => (
                    <Link
                      key={category.id}
                      to={`/books?category=${encodeURIComponent(category.slug)}`}
                      className="text-primary hover:text-primary-hover"
                    >
                      {category.name}
                    </Link>
                  ))}
                </dd>
              </>
            )}
          </dl>
        </div>
      </article>

      {data.description && (
        <section aria-labelledby="description-heading" className="flex flex-col gap-3">
          <h2 id="description-heading" className="text-lg font-semibold text-text">
            Giới thiệu sách
          </h2>
          <p className="whitespace-pre-line break-words leading-relaxed text-text">{data.description}</p>
        </section>
      )}

      <BookRecommendations slug={slug} />

      <ReviewSection book={data} onReviewSaved={book.reload} />
    </div>
  )
}

export function BookDetailPage() {
  const { slug = '' } = useParams()
  const { user } = useAuth()
  // Đổi sách hoặc đổi người dùng (đăng nhập, đăng xuất) thì dựng lại: tải lại dữ liệu theo phiên mới,
  // xóa số lượng đã chọn, form đánh giá đang nhập
  return <BookDetailView key={`${slug}:${user?.id ?? 'guest'}`} slug={slug} />
}
