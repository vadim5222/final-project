import { useState } from 'react'
import useAction from '../hooks/useAction'
import { useSession } from '../hooks/useSession'

export function FieldError({ error, name }) {
  const messages = error?.fields?.[name]
  if (!messages) return null
  return <small className="error" role="alert">{[messages].flat().join(' ')}</small>
}

export function ActionError({ error }) {
  if (!error) return null
  return <p className="error" role="alert">{error.fields?.non_field_errors?.join(' ') || error.message}</p>
}

export function DeleteButton({ path, name, onDelete }) {
  const action = useAction()
  const { notify } = useSession()
  async function remove() {
    if (!window.confirm('Удалить «' + name + '»? Это действие нельзя отменить.')) return
    if (await action.send(path, undefined, 'DELETE')) {
      notify('Запись удалена')
      onDelete()
    }
  }
  return (
    <div>
      <button className="text-link danger" disabled={action.busy} onClick={remove}>Удалить</button>
      <ActionError error={action.error} />
    </div>
  )
}

export function NameForm({ path, label, onSave }) {
  const [open, setOpen] = useState(false)
  const action = useAction()
  const { notify } = useSession()

  async function submit(event) {
    event.preventDefault()
    const name = event.currentTarget.elements.namedItem('name').value.trim()
    if (!name) return action.invalid({ name: 'Введите название.' })
    const item = await action.send(path, { name })
    if (item) {
      notify('Добавлено: ' + item.name)
      setOpen(false)
      onSave(item)
    }
  }

  if (!open) return <button className="text-link" onClick={() => setOpen(true)}>+ {label}</button>
  return (
    <form className="compact" onSubmit={submit}>
      <label>Название
        <input required name="name" maxLength="100" />
        <FieldError error={action.error} name="name" />
      </label>
      <div className="links">
        <button className="button" disabled={action.busy}>Сохранить</button>
        <button type="button" disabled={action.busy} onClick={() => { action.clear(); setOpen(false) }}>Отмена</button>
      </div>
      <ActionError error={action.error} />
    </form>
  )
}
