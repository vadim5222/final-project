import { useEffect, useRef } from 'react'
import { FormError } from './FormField'
import useSubmit from '../hooks/useSubmit'

export default function ConfirmAction({ title, children, confirmText, onConfirm, onClose }) {
  const dialog = useRef(null)
  const { busy, error, submit } = useSubmit()

  useEffect(() => {
    const node = dialog.current
    node.showModal()
    return () => node.close()
  }, [])

  function confirm(event) {
    event.preventDefault()
    submit(onConfirm)
  }

  return (
    <dialog ref={dialog} className="confirm-dialog" aria-label={title} onCancel={event => {
      event.preventDefault()
      if (!busy) onClose()
    }}>
      <form className="form" onSubmit={confirm}>
        <div><h2>{title}</h2><p>{children}</p></div>
        <FormError error={error} />
        <div className="form-actions">
          <button type="button" className="button button-outline" disabled={busy} onClick={onClose} autoFocus>Отмена</button>
          <button type="submit" className="button button-danger" disabled={busy}>
            {busy ? 'Выполняем…' : confirmText}
          </button>
        </div>
      </form>
    </dialog>
  )
}
