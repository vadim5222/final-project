import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import Feedback, { Problem } from '../components/Feedback'
import { ActionError, FieldError } from '../components/Forms'
import useData from '../hooks/useData'
import useAction from '../hooks/useAction'
import { useSession } from '../hooks/useSession'

// datetime-local принимает дату без часового пояса. В интерфейсе все сроки московские.
function localTime(value) {
  if (!value) return ''
  return new Date(Date.parse(value) + 3 * 3600000).toISOString().slice(0, 16)
}

export default function Editor() {
  const [params] = useSearchParams()
  const id = params.get('id')
  const valid = id === null || /^[1-9]\d*$/.test(id)
  const draft = useData(id && valid ? 'events/' + id + '/' : null)
  const sports = useData('sports/', true)
  const venues = useData('venues/', true)
  const action = useAction()
  const { notify } = useSession()
  const navigate = useNavigate()

  if (!valid) return <Problem status={404} message="Соревнование не найдено." />
  if (id && !draft.data) return <Feedback query={draft} />
  if (id && draft.data.status !== 'draft') {
    return <Problem status={409} message="Изменять можно только черновики." />
  }
  if (!sports.data || !venues.data) return <Feedback query={sports.data ? venues : sports} />
  const current = draft.data
  const back = id ? '/events/' + id : '/organizer'

  async function submit(event) {
    event.preventDefault()
    const body = Object.fromEntries(new FormData(event.currentTarget))
    body.title = body.title.trim()
    const errors = {}
    if (!body.title) errors.title = 'Введите название.'
    if (!Number.isInteger(Number(body.capacity)) || body.capacity < 1 || body.capacity > 2147483647) {
      errors.capacity = 'Введите целое число от 1 до 2147483647.'
    }
    if (body.deadline >= body.starts_at) errors.deadline = 'Приём заявок должен закончиться до старта.'
    if (Object.keys(errors).length) return action.invalid(errors)

    const result = id
      ? await action.send('events/' + id + '/', body, 'PUT')
      : await action.send('events/', body)
    if (result) {
      notify('Черновик сохранён')
      navigate('/events/' + result.id, { replace: true, state: { from: '/organizer' } })
    }
  }

  return (
    <section className="editor">
      <Link className="back" to="/organizer">← Мои старты</Link>
      <h1>{id ? 'Изменить черновик' : 'Новое соревнование'}</h1>
      {!sports.data.length || !venues.data.length ? (
        <p className="notice">Для создания старта администратору нужно добавить вид спорта и площадку.</p>
      ) : (
        <form className="form-grid" onSubmit={submit} key={id}>
          <label className="wide">Название
            <input name="title" defaultValue={current?.title} required maxLength="200" />
            <FieldError error={action.error} name="title" />
          </label>
          <label>Вид спорта
            <select name="sport_id" required defaultValue={current?.sport.id || ''}>
              <option value="" disabled>Выберите вид спорта</option>
              {sports.data.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
            <FieldError error={action.error} name="sport_id" />
          </label>
          <label>Площадка
            <select name="venue_id" required defaultValue={current?.venue.id || ''}>
              <option value="" disabled>Выберите площадку</option>
              {venues.data.map(v => <option key={v.id} value={v.id}>{v.name} · {v.address}</option>)}
            </select>
            <FieldError error={action.error} name="venue_id" />
          </label>
          <label>Формат
            <select name="format" defaultValue={current?.format}>
              <option value="individual">Личный</option>
              <option value="team">Командный</option>
            </select>
            <FieldError error={action.error} name="format" />
          </label>
          <label>Количество мест
            <input type="number" name="capacity" defaultValue={current?.capacity} min="1" max="2147483647" required />
            <FieldError error={action.error} name="capacity" />
          </label>
          <label>Приём заявок до (мск)
            <input name="deadline" type="datetime-local" defaultValue={localTime(current?.deadline)} required />
            <FieldError error={action.error} name="deadline" />
          </label>
          <label>Начало (мск)
            <input name="starts_at" type="datetime-local" defaultValue={localTime(current?.starts_at)} required />
            <FieldError error={action.error} name="starts_at" />
          </label>
          <div className="wide"><ActionError error={action.error} /></div>
          <div className="links wide">
            <button className="button" disabled={action.busy}>{action.busy ? 'Сохраняем…' : 'Сохранить черновик'}</button>
            <Link className="text-link" to={back}>Отмена</Link>
          </div>
        </form>
      )}
    </section>
  )
}
