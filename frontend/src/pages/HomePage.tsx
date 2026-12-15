import { useCallback } from 'react'
import { Link } from 'react-router'
import { getCategories } from '../api/catalog'
import { getHomeRecommendations, getPopularRecommendations } from '../api/recommendations'
import { RecommendationSection } from '../components/recommendations/RecommendationSection'
import { buttonClasses } from '../components/ui/buttonClasses'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../hooks/useAuth'
import { useGuestPreferences } from '../hooks/useGuestPreferences'

// Số khung giữ chỗ khi đang tải một kệ sách (đủ phủ một hàng trên màn hình lớn)
const SHELF_SKELETONS = 6

const loadBestsellers = () => getPopularRecommendations('bestseller')
const loadTopRated = () => getPopularRecommendations('top_rated')

// "Dành cho bạn" (04-goi-y.md mục 7): khách hàng nhận Hybrid theo hành vi; khách vãng lai nhận
// gợi ý theo thể loại quan tâm lưu trên trình duyệt, chưa chọn thì sách phổ biến.
function ForYouSection() {
  const { status } = useAuth()
  const { categoryIds, openChooser } = useGuestPreferences()
  const isGuest = status === 'guest'
  // Chỉ khách vãng lai gửi category_ids (khách hàng: server bỏ qua; quản trị viên: không có dữ liệu khách)
  const idsKey = isGuest ? [...categoryIds].sort((a, b) => a - b).join(',') : ''
  const load = useCallback(
    () => getHomeRecommendations(idsKey ? idsKey.split(',').map(Number) : undefined),
    [idsKey],
  )

  return (
    <RecommendationSection
      headingId="home-for-you"
      title="Dành cho bạn"
      cacheKey={`home:${idsKey}`}
      group="user"
      load={load}
      skeletonCount={SHELF_SKELETONS}
      headerAction={
        isGuest && (
          <button
            type="button"
            onClick={openChooser}
            className="min-h-9 rounded-control px-2 text-sm font-medium text-primary hover:bg-primary-soft hover:text-primary-hover"
          >
            {idsKey ? 'Đổi thể loại' : 'Chọn thể loại'}
          </button>
        )
      }
    />
  )
}

// Trang chủ: lời chào, lối tắt thể loại, các khối gợi ý
export function HomePage() {
  const { user } = useAuth()
  const categories = useAsync(getCategories)
  const categoryList = categories.data ?? []

  return (
    <div className="flex flex-col gap-8">
      <section className="rounded-card border border-border bg-primary-soft p-6 sm:p-8">
        <h1 className="text-xl font-semibold text-text sm:text-2xl">Nhà sách</h1>
        <p className="mt-2 text-text-muted">
          {user ? `Xin chào, ${user.full_name}.` : 'Chào mừng bạn đến với nhà sách trực tuyến.'}
        </p>
        <Link to="/books" className={buttonClasses('primary', 'md', 'mt-4')}>
          Khám phá sách
        </Link>
      </section>

      {categoryList.length > 0 && (
        <section aria-labelledby="home-categories" className="flex flex-col gap-3">
          <h2 id="home-categories" className="text-lg font-semibold text-text">
            Thể loại
          </h2>
          <ul className="flex gap-2 overflow-x-auto pb-1 sm:flex-wrap sm:overflow-visible">
            {categoryList.map((category) => (
              <li key={category.id} className="shrink-0">
                <Link
                  to={`/books?category=${encodeURIComponent(category.slug)}`}
                  className="inline-flex min-h-9 items-center rounded-full border border-border-strong bg-surface px-3 text-sm text-text hover:border-primary hover:text-primary"
                >
                  {category.name}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      <ForYouSection />
      {/* Bán chạy, đánh giá cao: luôn là Popularity nên không hiện câu mô tả nguồn */}
      <RecommendationSection
        headingId="home-bestsellers"
        title="Bán chạy"
        cacheKey="popular:bestseller"
        group="shared"
        load={loadBestsellers}
        showSource={false}
        skeletonCount={SHELF_SKELETONS}
      />
      <RecommendationSection
        headingId="home-top-rated"
        title="Đánh giá cao"
        cacheKey="popular:top_rated"
        group="shared"
        load={loadTopRated}
        showSource={false}
        skeletonCount={SHELF_SKELETONS}
      />
    </div>
  )
}
