import { cloneElement, useId } from 'react'

export function errorText(error, name) {
  const field = error?.fields?.[name]
  return Array.isArray(field) ? field.join(' ') : field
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
