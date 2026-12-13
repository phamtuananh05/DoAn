import { Link } from 'react-router'
import { lineProblem } from '../../lib/cartLines'
import type { CartLine } from '../../types/cart'
import { BookCover } from '../books/BookCover'
import { Price } from '../books/Price'
import { QuantityStepper } from '../books/QuantityStepper'
import { Button } from '../ui/Button'

export function CartLineRow({
  line,
  busy,
  onQuantityChange,
  onRemove,
}: {
  line: CartLine
  // Đang gửi thay đổi của dòng này: tắt các nút để không gửi chồng
  busy: boolean
  onQuantityChange: (quantity: number) => void
  onRemove: () => void
}) {
  const { book } = line
  const problem = lineProblem(line)
  // Sách ngừng bán không có trang chi tiết (404): tên không có liên kết
  const href = line.is_available ? `/books/${book.slug}` : null

  return (
    <li className="flex gap-3 py-4 sm:gap-4">
      <div className={`w-16 shrink-0 sm:w-20 ${line.is_available ? '' : 'opacity-50'}`}>
        {href ? (
          <Link to={href} tabIndex={-1} aria-hidden="true">
            <BookCover src={book.cover_image} title={book.title} />
          </Link>
        ) : (
          <BookCover src={book.cover_image} title={book.title} />
        )}
      </div>

      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <div className={`flex flex-col gap-0.5 ${line.is_available ? '' : 'opacity-60'}`}>
          {href ? (
            <Link to={href} className="line-clamp-2 font-medium text-text hover:text-primary">
              {book.title}
            </Link>
          ) : (
            <span className="line-clamp-2 font-medium text-text">{book.title}</span>
          )}
          {book.authors.length > 0 && (
            <span className="truncate text-sm text-text-muted">{book.authors.map((a) => a.name).join(', ')}</span>
          )}
          <Price amount={book.price} className="text-sm" />
        </div>

        {problem === 'UNAVAILABLE' && (
          <p className="text-sm font-medium text-danger">Ngừng kinh doanh. Vui lòng xóa sách này khỏi giỏ.</p>
        )}
        {problem === 'OUT_OF_STOCK' && (
          <p className="text-sm font-medium text-danger">
            {line.stock <= 0
              ? 'Sách đã hết hàng. Vui lòng xóa sách này khỏi giỏ.'
              : `Chỉ còn ${line.stock} cuốn. Vui lòng giảm số lượng.`}
          </p>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3">
          {line.is_available && line.stock > 0 ? (
            <QuantityStepper
              value={line.quantity}
              max={line.stock}
              itemName={book.title}
              disabled={busy}
              onChange={(quantity) => quantity !== line.quantity && onQuantityChange(quantity)}
            />
          ) : (
            <span className="text-sm text-text-muted">Số lượng: {line.quantity}</span>
          )}
          <div className="flex items-center gap-2">
            {line.is_available && <Price amount={line.line_total} />}
            <Button variant="ghost" size="sm" onClick={onRemove} disabled={busy} aria-label={`Xóa ${book.title} khỏi giỏ`}>
              Xóa
            </Button>
          </div>
        </div>
      </div>
    </li>
  )
}
