import { useCallback, useMemo, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { createAdminBook, getAdminBook, updateAdminBook } from '../api/admin/books'
import { getTaxonomyList } from '../api/admin/taxonomy'
import { getApiError } from '../api/errors'
import { AdminPageHeader } from '../components/admin/AdminPageHeader'
import { CoverUploader } from '../components/admin/CoverUploader'
import { EntityPicker } from '../components/admin/EntityPicker'
import { UnsavedChangesDialog } from '../components/admin/UnsavedChangesDialog'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { buttonClasses } from '../components/ui/buttonClasses'
import { Checkbox, TextArea, TextField } from '../components/ui/fields'
import { EmptyState, ErrorState, Skeleton } from '../components/ui/states'
import { useToast } from '../components/ui/toastContext'
import { useAsync } from '../hooks/useAsync'
import { useUnsavedChangesWarning } from '../hooks/useUnsavedChangesWarning'
import { errorMessage, fieldErrors } from '../lib/apiMessages'
import type { AdminBookDetail, AdminCategory } from '../types/admin'
import {
  EMPTY_BOOK_FORM,
  bookToFormValues,
  buildCreatePayload,
  buildUpdatePayload,
  isFormDirty,
  validateBookForm,
  type BookFormErrors,
  type BookFormValues,
} from './bookForm'

// Số thể loại tối đa mỗi lần tải (max_page_size của API); nhiều hơn thì tải tiếp trang sau
const CATEGORY_PAGE_SIZE = 100

async function loadAllCategories(): Promise<AdminCategory[]> {
  const items: AdminCategory[] = []
  for (let page = 1; ; page += 1) {
    const result = await getTaxonomyList('categories', {
      page_size: CATEGORY_PAGE_SIZE,
      page: page > 1 ? page : undefined,
    })
    items.push(...result.results)
    if (!result.next) return items
  }
}

const SECTION_CLASSES = 'flex flex-col gap-4 rounded-card border border-border bg-surface p-4 sm:p-6'

// /admin/books/new (thêm) và /admin/books/:id (sửa) — UC18
export function AdminBookFormPage() {
  const { id } = useParams()
  if (id === undefined) return <BookForm book={null} />
  // Id không phải số nguyên dương thì coi như không có sách, không gọi API
  if (!/^\d+$/.test(id) || Number(id) < 1) return <BookNotFound />
  return <EditBook key={id} bookId={Number(id)} />
}

function BookNotFound() {
  return (
    <EmptyState
      title="Không tìm thấy sách"
      description="Sách không tồn tại hoặc đường dẫn không đúng."
      action={
        <Link to="/admin/books" className={buttonClasses('secondary')}>
          Về danh sách sách
        </Link>
      }
    />
  )
}

// Trang sửa luôn tải lại sách từ server khi mở (không dùng dữ liệu của dòng trong danh sách)
function EditBook({ bookId }: { bookId: number }) {
  const load = useCallback(() => getAdminBook(bookId), [bookId])
  const { data, error, reload } = useAsync(load)
  if (error) {
    if (getApiError(error)?.status === 404) return <BookNotFound />
    return <ErrorState error={error} onRetry={reload} />
  }
  if (!data)
    return (
      <div aria-busy="true" aria-label="Đang tải sách" className="flex flex-col gap-4">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-96 w-full" />
      </div>
    )
  return <BookForm book={data} />
}

function BookForm({ book: loadedBook }: { book: AdminBookDetail | null }) {
  const navigate = useNavigate()
  const { showToast } = useToast()
  // Dữ liệu gốc để so sánh: sách vừa tải hoặc vừa lưu; thêm mới thì là form trống
  const [book, setBook] = useState(loadedBook)
  const initial = useMemo(() => (book ? bookToFormValues(book) : EMPTY_BOOK_FORM), [book])
  const [values, setValues] = useState<BookFormValues>(initial)
  const [errors, setErrors] = useState<BookFormErrors>({})
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)
  const [coverPending, setCoverPending] = useState(false)
  const categories = useAsync(loadAllCategories)

  const dirty = isFormDirty(values, initial) || coverPending
  const { blocker, allowNavigation } = useUnsavedChangesWarning(dirty && !saving)

  function update<K extends keyof BookFormValues>(key: K, value: BookFormValues[K]) {
    setValues((prev) => ({ ...prev, [key]: value }))
  }

  function toggleCategory(categoryId: number, checked: boolean) {
    setValues((prev) => ({
      ...prev,
      categoryIds: checked
        ? [...prev.categoryIds, categoryId]
        : prev.categoryIds.filter((idValue) => idValue !== categoryId),
    }))
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (saving) return
    const clientErrors = validateBookForm(values)
    setErrors(clientErrors)
    setFormError('')
    if (Object.keys(clientErrors).length > 0) return

    const payload = book ? buildUpdatePayload(values, book) : buildCreatePayload(values)
    if (book && Object.keys(payload).length === 0) {
      showToast('Không có thay đổi nào để lưu', 'info')
      return
    }

    setSaving(true)
    try {
      if (book) {
        const updated = await updateAdminBook(book.id, payload)
        setBook(updated)
        setValues(bookToFormValues(updated))
        setSaving(false)
        showToast('Đã lưu sách')
      } else {
        const created = await createAdminBook(payload)
        allowNavigation()
        showToast('Đã thêm sách')
        // Sang trang sửa để tải ảnh bìa
        void navigate(`/admin/books/${created.id}`, { replace: true })
      }
    } catch (err) {
      const { non_field_errors: nonField, ...byField } = fieldErrors(err)
      if (Object.keys(byField).length > 0) setErrors(byField)
      if (nonField) setFormError(nonField)
      else if (Object.keys(byField).length === 0) setFormError(errorMessage(err))
      setSaving(false)
    }
  }

  return (
    <form onSubmit={(event) => void handleSubmit(event)} noValidate className="flex flex-col gap-4">
      <AdminPageHeader
        title={book ? 'Sửa sách' : 'Thêm sách'}
        description={book ? book.title : 'Lưu sách trước, sau đó tải ảnh bìa.'}
        actions={
          <Link to="/admin/books" className={buttonClasses('secondary')}>
            Về danh sách
          </Link>
        }
      />
      {formError && <Alert>{formError}</Alert>}

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_18rem]">
        <div className="flex flex-col gap-4">
          <section aria-label="Thông tin sách" className={SECTION_CLASSES}>
            <TextField
              label="Tên sách"
              value={values.title}
              onChange={(event) => update('title', event.target.value)}
              error={errors.title}
              maxLength={255}
              required
            />
            <TextArea
              label="Mô tả"
              value={values.description}
              onChange={(event) => update('description', event.target.value)}
              error={errors.description}
              rows={6}
              required
            />
            <div className="grid gap-4 sm:grid-cols-2">
              <TextField
                label="Giá bán (VNĐ)"
                inputMode="numeric"
                value={values.price}
                onChange={(event) => update('price', event.target.value)}
                error={errors.price}
                required
              />
              <div className="flex flex-col gap-1.5">
                <TextField
                  label={book ? 'Tồn kho mới' : 'Tồn kho'}
                  inputMode="numeric"
                  value={values.stock}
                  onChange={(event) => update('stock', event.target.value)}
                  error={errors.stock}
                  hint={book ? 'Ghi đè giá trị tuyệt đối. Không đổi thì giữ nguyên tồn kho hiện tại.' : undefined}
                  required
                />
                {book && <p className="text-sm font-medium text-text">Tồn kho hiện tại: {book.stock}</p>}
              </div>
              <TextField
                label="Năm xuất bản"
                inputMode="numeric"
                value={values.publishYear}
                onChange={(event) => update('publishYear', event.target.value)}
                error={errors.publish_year}
                hint="Không bắt buộc."
              />
              <TextField
                label="Số trang"
                inputMode="numeric"
                value={values.pages}
                onChange={(event) => update('pages', event.target.value)}
                error={errors.pages}
                hint="Không bắt buộc."
              />
            </div>
          </section>

          <section aria-label="Tác giả, nhà xuất bản, thể loại" className={SECTION_CLASSES}>
            <EntityPicker
              kind="authors"
              label="Tác giả"
              noun="tác giả"
              multiple
              selected={values.authors}
              onChange={(next) => update('authors', next)}
              error={errors.author_ids}
              hint="Thứ tự trong danh sách là thứ tự hiển thị trên trang sách."
            />
            <EntityPicker
              kind="publishers"
              label="Nhà xuất bản"
              noun="nhà xuất bản"
              selected={values.publisher ? [values.publisher] : []}
              onChange={(next) => update('publisher', next[0] ?? null)}
              error={errors.publisher_id}
            />
            <fieldset className="flex flex-col gap-1.5">
              <legend className="mb-1.5 text-sm font-medium text-text">Thể loại</legend>
              {categories.data ? (
                <div className="grid gap-x-4 sm:grid-cols-2">
                  {categories.data.map((category) => (
                    <Checkbox
                      key={category.id}
                      label={category.name}
                      checked={values.categoryIds.includes(category.id)}
                      onChange={(event) => toggleCategory(category.id, event.target.checked)}
                    />
                  ))}
                </div>
              ) : categories.error ? (
                <ErrorState error={categories.error} onRetry={categories.reload} />
              ) : (
                <Skeleton className="h-20 w-full" />
              )}
              {errors.category_ids && <p className="text-sm text-danger">{errors.category_ids}</p>}
            </fieldset>
          </section>
        </div>

        <div className="flex flex-col gap-4">
          <section aria-label="Trạng thái" className={SECTION_CLASSES}>
            <Checkbox
              label="Đang bán"
              checked={values.isActive}
              onChange={(event) => update('isActive', event.target.checked)}
            />
            <p className="text-sm text-text-muted">Bỏ chọn để ẩn sách khỏi cửa hàng và gợi ý. Sách không bị xóa.</p>
          </section>
          <section aria-label="Ảnh bìa" className={SECTION_CLASSES}>
            <h2 className="font-semibold text-text">Ảnh bìa</h2>
            {book ? (
              <CoverUploader
                book={book}
                onPendingChange={setCoverPending}
                // Chỉ lấy ảnh mới; giữ nguyên dữ liệu gốc khác để không làm lệch so sánh "đã sửa"
                onUploaded={(updated) => setBook((prev) => prev && { ...prev, cover_image: updated.cover_image })}
              />
            ) : (
              <p className="text-sm text-text-muted">Tải ảnh bìa sau khi đã thêm sách.</p>
            )}
          </section>
        </div>
      </div>

      <div className="flex justify-end">
        <Button type="submit" loading={saving} loadingText="Đang lưu…">
          {book ? 'Lưu thay đổi' : 'Thêm sách'}
        </Button>
      </div>

      <UnsavedChangesDialog blocker={blocker} />
    </form>
  )
}
