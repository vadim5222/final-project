import { Link, useNavigate } from 'react-router-dom'
import { request } from '../api/client'
import { Empty, Resource } from '../components/Feedback'
import FormField, { errorText } from '../components/FormField'
import useData from '../hooks/useData'
import useSubmit from '../hooks/useSubmit'
import { useToast } from '../hooks/useToasts'

export default function Editor() {
  const sports = useData('sports/', { allPages: true })
  const { busy, error, submit } = useSubmit()
  const navigate = useNavigate()
  const notify = useToast()

  function createSection(event) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const body = {
      name: fields.get('name').trim(),
      sport: Number(fields.get('sport')),
      description: fields.get('description').trim(),
      is_published: fields.has('is_published'),
    }
    submit(async signal => {
      await request('sections/', { method: 'POST', body, authenticated: true, signal })
      signal.throwIfAborted()
      notify('Секция добавлена.')
      navigate('/management', { replace: true })
    })
  }

  return (
    <section className="panel editor-panel">
      <Link className="back-link" to="/management">← К управлению</Link>
      <h1>Новая секция</h1>
      <Resource resource={sports} pending="Загружаем виды спорта…">
        {items => items.length ? (
          <form className="form" onSubmit={createSection}>
            {error && <div className="form-error" role="alert">
              <p>{error.message}</p>
              {errorText(error, 'non_field_errors') && <p>{errorText(error, 'non_field_errors')}</p>}
            </div>}
            <FormField label="Название" error={errorText(error, 'name')}>
              <input name="name" required maxLength={120} />
            </FormField>
            <FormField label="Вид спорта" error={errorText(error, 'sport')}>
              <select name="sport" defaultValue="" required>
                <option value="" disabled>Выберите вид спорта</option>
                {items.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
              </select>
            </FormField>
            <FormField label="Описание" error={errorText(error, 'description')}>
              <textarea name="description" rows={4} />
            </FormField>
            <label className="checkbox-field">
              <input type="checkbox" name="is_published" /> Опубликовать в каталоге
            </label>
            <div className="form-actions">
              <button type="submit" className="button button-primary" disabled={busy}>{busy ? 'Сохраняем…' : 'Сохранить секцию'}</button>
              <Link className="button button-outline" to="/management">Отмена</Link>
            </div>
          </form>
        ) : <Empty title="Справочник видов спорта пуст">
          <p>Добавьте вид спорта в Django Admin, чтобы создать секцию.</p>
        </Empty>}
      </Resource>
    </section>
  )
}
