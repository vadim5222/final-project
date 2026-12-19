import { useRef, useState } from 'react'
import { ApiError, request } from '../api/client'
import { Resource } from './Feedback'
import FormField, { errorText, FormError } from './FormField'
import useData from '../hooks/useData'
import useSubmit from '../hooks/useSubmit'
import { useToast } from '../hooks/useToasts'
import { weekdays } from '../labels'

function ScheduleForm({ group, slots }) {
  const [saved, setSaved] = useState(() => slots.map(slot => ({ ...slot, key: slot.id })))
  const [rows, setRows] = useState(saved)
  const nextKey = useRef(0)
  const { busy, error, submit, clearError } = useSubmit()
  const notify = useToast()

  function change(key, name, value) {
    setRows(current => current.map(row => row.key === key ? { ...row, [name]: value } : row))
  }

  function add() {
    const key = `new-${++nextKey.current}`
    setRows(current => [...current, { key, weekday: 1, starts_at: '', ends_at: '' }])
  }

  function save(event) {
    event.preventDefault()
    submit(async signal => {
      const body = rows.map(({ weekday, starts_at, ends_at }) => ({ weekday, starts_at, ends_at }))
      const starts = new Set()
      const fields = body.map(slot => {
        const errors = {}
        const start = `${slot.weekday}/${slot.starts_at}`
        if (starts.has(start)) errors.starts_at = 'Это время в выбранный день уже указано.'
        if (slot.ends_at <= slot.starts_at) errors.ends_at = 'Конец тренировки должен быть позже начала.'
        starts.add(start)
        return errors
      })
      if (fields.some(row => Object.keys(row).length)) {
        throw new ApiError('Проверьте время тренировок.', { status: 400, fields: { slots: fields } })
      }

      const result = await request(`groups/${group}/schedule/`, {
        method: 'PUT', body: { slots: body }, authenticated: true, signal,
      })
      signal.throwIfAborted()
      const next = result.slots.map(slot => ({ ...slot, key: slot.id }))
      setSaved(next)
      setRows(next)
      notify('Расписание сохранено.')
    })
  }

  const scheduleError = errorText(error, 'slots')
  return (
    <form className="form" onSubmit={save}>
      <FormError error={error} />
      {scheduleError && <p className="field-error" role="alert">{scheduleError}</p>}
      {!rows.length && <p className="muted">Тренировки ещё не добавлены.</p>}
      <fieldset className="form-fields" disabled={busy}>
        {rows.map((row, index) => {
          const rowError = { fields: error?.fields?.slots?.[index] }
          return (
            <div className="schedule-fields" key={row.key}>
              <FormField label="День недели" error={errorText(rowError, 'weekday')}>
                <select name="weekday" value={row.weekday}
                  onChange={event => change(row.key, 'weekday', Number(event.target.value))}>
                  {weekdays.map((day, dayIndex) => <option value={dayIndex + 1} key={day}>{day}</option>)}
                </select>
              </FormField>
              <FormField label="Начало" error={errorText(rowError, 'starts_at')}>
                <input name="starts_at" type="time" required value={row.starts_at}
                  onChange={event => change(row.key, 'starts_at', event.target.value)} />
              </FormField>
              <FormField label="Окончание" error={errorText(rowError, 'ends_at')}>
                <input name="ends_at" type="time" required value={row.ends_at}
                  onChange={event => change(row.key, 'ends_at', event.target.value)} />
              </FormField>
              <button type="button" className="button button-outline"
                onClick={() => setRows(current => current.filter(slot => slot.key !== row.key))}>Убрать</button>
            </div>
          )
        })}
      </fieldset>
      <div className="form-actions">
        <button type="submit" className="button button-primary" disabled={busy}>
          {busy ? 'Сохраняем…' : 'Сохранить расписание'}
        </button>
        <button type="button" className="button button-outline" disabled={busy} onClick={add}>Добавить время</button>
        {rows !== saved && <button type="button" className="button button-plain" disabled={busy}
          onClick={() => { setRows(saved); clearError() }}>Отменить правки</button>}
      </div>
    </form>
  )
}

export default function ScheduleEditor({ group }) {
  const schedule = useData(`groups/${group}/schedule/`, { authenticated: true })
  return (
    <section className="panel editor-panel schedule-editor">
      <h2>Расписание группы</h2>
      <Resource resource={schedule} pending="Загружаем расписание…">
        {data => <ScheduleForm group={group} slots={data.slots} />}
      </Resource>
    </section>
  )
}
