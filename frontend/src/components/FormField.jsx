import { cloneElement, useId } from 'react'

export function errorText(error, name) {
  const field = error?.fields?.[name]
  if (Array.isArray(field)) return field.filter(value => typeof value === 'string').join(' ')
  return typeof field === 'string' ? field : ''
}

export function FormError({ error }) {
  if (!error) return null
  const extra = errorText(error, 'non_field_errors')
  return (
    <div className="form-error" role="alert">
      <p>{error.message}</p>
      {extra && <p>{extra}</p>}
    </div>
  )
}

export default function FormField({ label, error, children }) {
  const id = useId()
  return (
    <label className="field">
      <span>{label}</span>
      {cloneElement(children, {
        'aria-invalid': error ? true : undefined,
        'aria-describedby': error ? id : undefined,
      })}
      {error && <small className="field-error" id={id}>{error}</small>}
    </label>
  )
}
