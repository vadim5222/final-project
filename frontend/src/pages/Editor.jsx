import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { request } from '../api/client'
import Feedback, { FormError } from '../components/Feedback'
import useData from '../hooks/useData'
import { useSession } from '../hooks/useSession'

export default function Editor() {
  const sports = useData('sports/', true)
  const venues = useData('venues/', true)
  const [error, setError] = useState(null)
  const [saving, setSaving] = useState(false)
  const { notify } = useSession()
  const navigate = useNavigate()

  async function submit(event) {
    event.preventDefault()
    const body = Object.fromEntries(new FormData(event.currentTarget))
    if (body.deadline >= body.starts_at) {
      setError(new Error('Приём заявок должен закончиться до старта.'))
      return
    }

    setSaving(true)
    setError(null)
    try {
      const draft = await request('events/', { body })
      notify('Черновик сохранён')
      navigate('/events/' + draft.id, { replace: true, state: { from: '/organizer' } })
    } catch (error) {
      setError(error)
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="editor">
      <Link className="back" to="/organizer">← Мои старты</Link>
      <h1>Новое соревнование</h1>
      <Feedback query={sports.data ? venues : sports} />
      {sports.data && venues.data && (
        !sports.data.length || !venues.data.length
          ? <p className="notice">Для создания старта администратору нужно добавить вид спорта и площадку.</p>
          : <form className="form-grid" onSubmit={submit}>
            <label className="wide">Название
              <input name="title" required maxLength="200" pattern=".*\S.*" />
            </label>
            <label>Вид спорта
              <select name="sport_id" required defaultValue="">
                <option value="" disabled>Выберите вид спорта</option>
                {sports.data.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </label>
            <label>Площадка
              <select name="venue_id" required defaultValue="">
                <option value="" disabled>Выберите площадку</option>
                {venues.data.map(v => <option key={v.id} value={v.id}>{v.name} · {v.address}</option>)}
              </select>
            </label>
            <label>Формат
              <select name="format">
                <option value="individual">Личный</option>
                <option value="team">Командный</option>
              </select>
            </label>
            <label>Количество мест
              <input type="number" name="capacity" min="1" max="2147483647" required />
            </label>
            <label>Приём заявок до (мск)
              <input name="deadline" type="datetime-local" required />
            </label>
            <label>Начало (мск)
              <input name="starts_at" type="datetime-local" required />
            </label>
            <div className="wide"><FormError error={error} /></div>
            <div className="links wide">
              <button className="button" disabled={saving}>{saving ? 'Сохраняем…' : 'Сохранить черновик'}</button>
              <Link className="text-link" to="/organizer">Отмена</Link>
            </div>
          </form>
      )}
    </section>
  )
}
