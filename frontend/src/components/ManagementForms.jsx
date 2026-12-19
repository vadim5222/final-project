import { Link, useNavigate } from 'react-router-dom'
import { ApiError, request } from '../api/client'
import { Empty, Loading, Problem, Resource } from './Feedback'
import FormField, { errorText, FormError } from './FormField'
import useData from '../hooks/useData'
import useSubmit from '../hooks/useSubmit'
import { useToast } from '../hooks/useToasts'
import { levels, moscowDateTimeInput } from '../labels'

const secured = { authenticated: true, allPages: true }

function requireName(body, errors = {}) {
  if (!body.name) errors.name = 'Укажите название.'
  if (Object.keys(errors).length) throw new ApiError('Проверьте поля.', { status: 400, fields: errors })
  return body
}

function SaveForm({ entity, record, initial, back, fields, children }) {
  const { busy, error, submit } = useSubmit()
  const navigate = useNavigate()
  const notify = useToast()

  function save(event) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    submit(async signal => {
      const values = fields(form)
      const body = record ? Object.fromEntries(
        Object.entries(values).filter(([field, value]) => value !== initial[field]),
      ) : values
      if (!record || Object.keys(body).length) {
        await request(record ? `${entity}/${record.id}/` : `${entity}/`, {
          method: record ? 'PATCH' : 'POST', body, authenticated: true, signal,
        })
      }
      signal.throwIfAborted()
      notify(record ? 'Изменения сохранены.' : entity === 'sections' ? 'Секция добавлена.' : 'Группа добавлена.')
      navigate(back, { replace: true })
    })
  }

  return (
    <form className="form" onSubmit={save}>
      <FormError error={error} />
      <fieldset className="form-fields" disabled={busy}>
        {children(error)}
      </fieldset>
      <div className="form-actions">
        <button type="submit" className="button button-primary" disabled={busy}>
          {busy ? 'Сохраняем…' : entity === 'sections' ? 'Сохранить секцию' : 'Сохранить группу'}
        </button>
        <Link className="button button-outline" to={back}>Отмена</Link>
      </div>
    </form>
  )
}

export function SectionForm({ record, back }) {
  const sports = useData('sports/', { allPages: true })
  const initial = {
    name: record?.name ?? '',
    sport: record?.sport.id ?? '',
    description: record?.description ?? '',
    is_published: record?.is_published ?? false,
  }

  function values(form) {
    return requireName({
      name: form.get('name').trim(),
      sport: Number(form.get('sport')),
      description: form.get('description').trim(),
      is_published: form.has('is_published'),
    })
  }

  return (
    <Resource resource={sports} pending="Загружаем виды спорта…">
      {items => items.length ? (
        <SaveForm entity="sections" record={record} initial={initial} back={back} fields={values}>
          {error => <>
            <FormField label="Название" error={errorText(error, 'name')}>
              <input name="name" required maxLength={120} defaultValue={initial.name} />
            </FormField>
            <FormField label="Вид спорта" error={errorText(error, 'sport')}>
              <select name="sport" defaultValue={initial.sport} required>
                <option value="" disabled>Выберите вид спорта</option>
                {items.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
              </select>
            </FormField>
            <FormField label="Описание" error={errorText(error, 'description')}>
              <textarea name="description" rows={4} defaultValue={initial.description} />
            </FormField>
            <label className="checkbox-field">
              <input type="checkbox" name="is_published" defaultChecked={initial.is_published} /> Опубликовать в каталоге
            </label>
          </>}
        </SaveForm>
      ) : <Empty title="Справочник видов спорта пуст">
        <p>Добавьте вид спорта в Django Admin, чтобы создать секцию.</p>
      </Empty>}
    </Resource>
  )
}

function GroupSelect({ name, label, initial, options, error }) {
  return (
    <FormField label={label} error={errorText(error, name)}>
      <select name={name} defaultValue={initial} required>
        <option value="" disabled>Выберите из списка</option>
        {options.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select>
    </FormField>
  )
}

export function GroupForm({ record, back }) {
  const sections = useData('sections/?visibility=all', secured)
  const venues = useData('venues/', { allPages: true })
  const users = useData('users/', secured)
  const resources = [sections, venues, users]
  const failed = resources.find(resource => resource.error)
  if (failed) return <Problem error={failed.error} onRetry={failed.reload} busy={failed.loading} />
  if (resources.some(resource => !resource.data)) return <Loading>Загружаем справочники…</Loading>

  const coaches = users.data.filter(user => user.role === 'coach')
    .map(user => ({ id: user.id, name: user.username }))
  if (!sections.data.length || !venues.data.length || !coaches.length) {
    return <Empty title="Для группы нужны секция, площадка и тренер">
      <p>Проверьте справочники и назначение ролей.</p>
      <Link to={back}>Вернуться в управление</Link>
    </Empty>
  }

  const initial = {
    name: record?.name ?? '',
    section: record?.section.id ?? '',
    venue: record?.venue.id ?? '',
    coach: record?.coach.id ?? '',
    level: record?.level ?? '',
    capacity: record?.capacity ?? '',
    starts_on: record?.starts_on ?? '',
    ends_on: record?.ends_on ?? '',
    enrollment_deadline: record ? moscowDateTimeInput(record.enrollment_deadline) : '',
    is_open: record?.is_open ?? false,
  }

  function values(form) {
    const body = {
      name: form.get('name').trim(),
      section: Number(form.get('section')),
      venue: Number(form.get('venue')),
      coach: Number(form.get('coach')),
      level: form.get('level'),
      capacity: Number(form.get('capacity')),
      starts_on: form.get('starts_on'),
      ends_on: form.get('ends_on'),
      enrollment_deadline: form.get('enrollment_deadline'),
      is_open: form.has('is_open'),
    }
    const errors = {}
    if (!Number.isSafeInteger(body.capacity) || body.capacity < 1) {
      errors.capacity = 'Введите целое положительное число.'
    }
    if (body.ends_on < body.starts_on) errors.ends_on = 'Конец сезона должен быть не раньше начала.'
    if (body.enrollment_deadline.slice(0, 10) >= body.starts_on) {
      errors.enrollment_deadline = 'Срок набора должен закончиться до даты начала сезона.'
    }
    return requireName(body, errors)
  }

  return (
    <SaveForm entity="groups" record={record} initial={initial} back={back} fields={values}>
      {error => <>
        <FormField label="Название" error={errorText(error, 'name')}>
          <input name="name" required maxLength={120} defaultValue={initial.name} />
        </FormField>
        <div className="field-grid">
          <GroupSelect name="section" label="Секция" initial={initial.section} options={sections.data} error={error} />
          <GroupSelect name="venue" label="Площадка" initial={initial.venue} options={venues.data} error={error} />
          <GroupSelect name="coach" label="Тренер" initial={initial.coach} options={coaches} error={error} />
          <GroupSelect name="level" label="Уровень подготовки" initial={initial.level}
            options={Object.entries(levels).map(([id, name]) => ({ id, name }))} error={error} />
          <FormField label="Вместимость" error={errorText(error, 'capacity') ||
            (error?.code === 'capacity_below_confirmed' ? error.message : '')}>
            <input name="capacity" type="number" min={1} step={1} required defaultValue={initial.capacity} />
          </FormField>
          <FormField label="Приём заявок до (МСК)" error={errorText(error, 'enrollment_deadline')}>
            <input name="enrollment_deadline" type="datetime-local" required defaultValue={initial.enrollment_deadline} />
          </FormField>
          <FormField label="Начало сезона" error={errorText(error, 'starts_on')}>
            <input name="starts_on" type="date" required defaultValue={initial.starts_on} />
          </FormField>
          <FormField label="Конец сезона" error={errorText(error, 'ends_on')}>
            <input name="ends_on" type="date" required defaultValue={initial.ends_on} />
          </FormField>
        </div>
        <label className="checkbox-field">
          <input type="checkbox" name="is_open" defaultChecked={initial.is_open} /> Открыть набор
        </label>
      </>}
    </SaveForm>
  )
}
