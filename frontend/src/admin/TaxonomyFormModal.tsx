import { useId, useState, type FormEvent } from 'react'
import { createTaxonomy, updateTaxonomy } from '../api/admin/taxonomy'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { TextArea, TextField } from '../components/ui/fields'
import { Modal } from '../components/ui/Modal'
import { useToast } from '../components/ui/toastContext'
import { errorMessage, fieldErrors } from '../lib/apiMessages'
import type { TaxonomyItem, TaxonomyPayload } from '../types/admin'
import { taxonomyText, type TaxonomyConfig } from './taxonomyConfig'

/**
 * Thêm (`item = null`) hoặc sửa thể loại, tác giả, NXB. Sửa thì chỉ gửi trường đã đổi;
 * không đổi gì thì đóng luôn. Lỗi từng trường (tên trùng...) hiện dưới ô.
 */
export function TaxonomyFormModal({
  config,
  item,
  onSaved,
  onClose,
}: {
  config: TaxonomyConfig
  item: TaxonomyItem | null
  onSaved: () => void
  onClose: () => void
}) {
  const formId = useId()
  const { showToast } = useToast()
  const textKey = config.textField?.key
  const [name, setName] = useState(item?.name ?? '')
  const [text, setText] = useState(item && textKey ? taxonomyText(item, textKey) : '')
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)

  function buildPayload(): TaxonomyPayload {
    const payload: TaxonomyPayload = {}
    const trimmedName = name.trim()
    if (!item || trimmedName !== item.name) payload.name = trimmedName
    if (textKey) {
      const trimmedText = text.trim()
      if (!item || trimmedText !== taxonomyText(item, textKey)) payload[textKey] = trimmedText
    }
    return payload
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (saving) return
    const trimmedName = name.trim()
    if (!trimmedName) {
      setErrors({ name: `Vui lòng nhập tên ${config.noun}.` })
      return
    }
    if (trimmedName.length > config.nameMaxLength) {
      setErrors({ name: `Tên tối đa ${config.nameMaxLength} ký tự.` })
      return
    }
    const payload = buildPayload()
    if (item && Object.keys(payload).length === 0) {
      onClose()
      return
    }

    setSaving(true)
    setErrors({})
    setFormError('')
    try {
      if (item) await updateTaxonomy(config.kind, item.id, payload)
      else await createTaxonomy(config.kind, payload)
      showToast(item ? `Đã lưu ${config.noun}` : `Đã thêm ${config.noun}`)
      onSaved()
    } catch (err) {
      const byField = fieldErrors(err)
      const { non_field_errors: nonField, ...rest } = byField
      if (Object.keys(rest).length > 0) setErrors(rest)
      if (nonField) setFormError(nonField)
      else if (Object.keys(rest).length === 0) setFormError(errorMessage(err))
      setSaving(false)
    }
  }

  return (
    <Modal
      title={item ? `Sửa ${config.noun}` : `Thêm ${config.noun}`}
      onClose={() => !saving && onClose()}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Hủy
          </Button>
          <Button type="submit" form={formId} loading={saving} loadingText="Đang lưu…">
            {item ? 'Lưu' : 'Thêm'}
          </Button>
        </>
      }
    >
      <form id={formId} onSubmit={(event) => void handleSubmit(event)} noValidate className="flex flex-col gap-4">
        {formError && <Alert>{formError}</Alert>}
        <TextField
          label="Tên"
          value={name}
          onChange={(event) => setName(event.target.value)}
          error={errors.name}
          maxLength={config.nameMaxLength}
          required
        />
        {config.textField && (
          <TextArea
            label={config.textField.label}
            value={text}
            onChange={(event) => setText(event.target.value)}
            error={errors[config.textField.key]}
            rows={4}
            hint="Không bắt buộc."
          />
        )}
      </form>
    </Modal>
  )
}
