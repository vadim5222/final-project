import { useState } from 'react'
import { ApiError, request } from '../api/client'
import ConfirmAction from './ConfirmAction'
import FormField, { errorText, FormError } from './FormField'
import useSubmit from '../hooks/useSubmit'
import { useToast } from '../hooks/useToasts'
import { moscowDateTimeInput } from '../labels'

function CoachDecision({ id, onChanged }) {
  const [rejecting, setRejecting] = useState(false)
  const { busy, error, submit, clearError } = useSubmit()
  const notify = useToast()

  function decide(action, reason = '') {
    submit(async signal => {
      if (action === 'reject' && !reason) {
        throw new ApiError('Проверьте поля.', {
          status: 400, fields: { reason: 'Укажите причину отказа.' },
        })
      }
      const body = action === 'reject' ? { action, reason } : { action }
      const result = await request(`enrollments/${id}/decision/`, {
        method: 'POST', body, authenticated: true, signal,
      })
      signal.throwIfAborted()
      notify(action === 'approve' ? 'Заявка подтверждена.' : 'Заявка отклонена.')
      onChanged(result)
    })
  }

  return (
    <div className="record-actions">
      <h3>Решение по заявке</h3>
      <FormError error={error} />
      {rejecting ? (
        <form className="form" onSubmit={event => {
          event.preventDefault()
          decide('reject', new FormData(event.currentTarget).get('reason').trim())
        }}>
          <FormField label="Причина отказа" error={errorText(error, 'reason')}>
            <textarea name="reason" rows={3} maxLength={1000} required disabled={busy} />
          </FormField>
          <div className="form-actions">
            <button type="submit" className="button button-danger" disabled={busy}>
              {busy ? 'Сохраняем…' : 'Отклонить заявку'}
            </button>
            <button type="button" className="button button-outline" disabled={busy} onClick={() => {
              setRejecting(false)
              clearError()
            }}>Отмена</button>
          </div>
        </form>
      ) : (
        <div className="form-actions">
          <button type="button" className="button button-primary" disabled={busy} onClick={() => decide('approve')}>
            {busy ? 'Сохраняем…' : 'Подтвердить заявку'}
          </button>
          <button type="button" className="button button-outline" disabled={busy} onClick={() => {
            setRejecting(true)
            clearError()
          }}>Отклонить заявку</button>
        </div>
      )}
    </div>
  )
}

function OwnerCancellation({ id, onChanged }) {
  const [confirming, setConfirming] = useState(false)
  const notify = useToast()

  async function cancel(signal) {
    const result = await request(`enrollments/${id}/cancel/`, {
      method: 'POST', body: {}, authenticated: true, signal,
    })
    signal.throwIfAborted()
    setConfirming(false)
    notify('Заявка отменена.')
    onChanged(result)
  }

  return (
    <div className="record-actions">
      <button type="button" className="button button-outline" onClick={() => setConfirming(true)}>Отменить заявку</button>
      {confirming && <ConfirmAction title="Отменить заявку?" confirmText="Отменить заявку"
        onClose={() => setConfirming(false)} onConfirm={cancel}>
        Отмена завершает заявку на этот сезон.
      </ConfirmAction>}
    </div>
  )
}

export default function EnrollmentActions({ record, coach, onChanged }) {
  const beforeSeason = record.group.starts_on > moscowDateTimeInput().slice(0, 10)
  if (!beforeSeason) return null
  if (coach) {
    return record.status === 'pending' ? <CoachDecision id={record.id} onChanged={onChanged} /> : null
  }
  return ['pending', 'approved'].includes(record.status)
    ? <OwnerCancellation id={record.id} onChanged={onChanged} /> : null
}
