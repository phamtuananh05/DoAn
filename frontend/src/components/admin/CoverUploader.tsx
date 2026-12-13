import { useEffect, useId, useRef, useState, type ChangeEvent } from 'react'
import { uploadBookCover } from '../../api/admin/books'
import { getApiError } from '../../api/errors'
import { errorMessage, fieldErrors } from '../../lib/apiMessages'
import type { AdminBookDetail } from '../../types/admin'
import { BookCover } from '../books/BookCover'
import { Button } from '../ui/Button'
import { useToast } from '../ui/toastContext'

// Giới hạn ảnh bìa (03-api.md mục 10.1): chỉ để báo sớm, server kiểm tra lại nội dung file
const COVER_TYPES = ['image/jpeg', 'image/png', 'image/webp']
const COVER_MAX_BYTES = 2 * 1024 * 1024

// Lỗi ảnh bìa từ server: INVALID_FILE hoặc VALIDATION_ERROR đều đặt ở details.file
function coverError(err: unknown): string {
  const apiError = getApiError(err)
  if (apiError?.code === 'INVALID_FILE') {
    const file = apiError.details.file
    const first = Array.isArray(file) ? file.find((v) => typeof v === 'string') : file
    return typeof first === 'string' ? first : apiError.message
  }
  return fieldErrors(err).file ?? errorMessage(err)
}

/**
 * Ảnh bìa của sách đã lưu: chọn file → xem trước (URL tạm, thu hồi khi đổi hoặc rời trang)
 * → "Tải ảnh lên". `onPendingChange(true)` khi đã chọn mà chưa tải lên (để cảnh báo rời trang).
 */
export function CoverUploader({
  book,
  onUploaded,
  onPendingChange,
}: {
  book: AdminBookDetail
  onUploaded: (book: AdminBookDetail) => void
  onPendingChange: (pending: boolean) => void
}) {
  const inputId = useId()
  const inputRef = useRef<HTMLInputElement>(null)
  const { showToast } = useToast()
  const [file, setFile] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [error, setError] = useState('')
  const [uploading, setUploading] = useState(false)

  // Thu hồi URL xem trước cũ khi đổi ảnh hoặc rời trang
  useEffect(() => {
    if (!previewUrl) return
    return () => URL.revokeObjectURL(previewUrl)
  }, [previewUrl])

  function reset() {
    setFile(null)
    setPreviewUrl(null)
    onPendingChange(false)
    if (inputRef.current) inputRef.current.value = ''
  }

  function handleChange(event: ChangeEvent<HTMLInputElement>) {
    const chosen = event.target.files?.[0] ?? null
    setError('')
    if (!chosen) {
      reset()
      return
    }
    if (!COVER_TYPES.includes(chosen.type)) {
      reset()
      setError('Ảnh bìa phải có định dạng JPG, PNG hoặc WebP.')
      return
    }
    if (chosen.size > COVER_MAX_BYTES) {
      reset()
      setError('Ảnh bìa tối đa 2 MB.')
      return
    }
    setFile(chosen)
    setPreviewUrl(URL.createObjectURL(chosen))
    onPendingChange(true)
  }

  async function handleUpload() {
    if (!file || uploading) return
    setUploading(true)
    setError('')
    try {
      const updated = await uploadBookCover(book.id, file)
      reset()
      onUploaded(updated)
      showToast('Đã cập nhật ảnh bìa')
    } catch (err) {
      setError(coverError(err))
    } finally {
      setUploading(false)
    }
  }

  const describedBy = error ? `${inputId}-error` : `${inputId}-hint`

  return (
    <div className="flex flex-col gap-3">
      <div className="mx-auto w-40">
        {previewUrl ? (
          <div className="aspect-[2/3] w-full overflow-hidden rounded-control bg-surface-muted">
            <img src={previewUrl} alt="Xem trước ảnh bìa mới" className="h-full w-full object-cover" />
          </div>
        ) : (
          <BookCover src={book.cover_image} title={book.title} eager />
        )}
      </div>
      <div className="flex flex-col gap-1.5">
        <label htmlFor={inputId} className="text-sm font-medium text-text">
          Chọn ảnh bìa
        </label>
        <input
          ref={inputRef}
          id={inputId}
          type="file"
          accept={COVER_TYPES.join(',')}
          onChange={handleChange}
          disabled={uploading}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          className="text-sm text-text file:mr-3 file:rounded-control file:border file:border-border-strong file:bg-surface file:px-3 file:py-1.5 file:text-text"
        />
        {error ? (
          <p id={`${inputId}-error`} className="text-sm text-danger">
            {error}
          </p>
        ) : (
          <p id={`${inputId}-hint`} className="text-sm text-text-muted">
            JPG, PNG hoặc WebP, tối đa 2 MB.
          </p>
        )}
      </div>
      {file && (
        <div className="flex flex-wrap gap-2">
          <Button onClick={() => void handleUpload()} loading={uploading} loadingText="Đang tải lên…">
            Tải ảnh lên
          </Button>
          <Button variant="secondary" onClick={reset} disabled={uploading}>
            Bỏ chọn
          </Button>
        </div>
      )}
    </div>
  )
}
