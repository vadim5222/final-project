import { useState } from 'react'
import { Link } from 'react-router-dom'
import { request } from '../api/client'
import ConfirmAction from '../components/ConfirmAction'
import DataTable from '../components/DataTable'
import { Empty, Resource } from '../components/Feedback'
import { FormError, errorText } from '../components/FormField'
import ReportAnalytics from '../components/ReportAnalytics'
import { CalendarControls, download, shiftDay, today, trainingLabel, useCalendar } from '../components/TrainingCalendar'
import useData from '../hooks/useData'
import useSubmit from '../hooks/useSubmit'
import { useToast } from '../hooks/useToasts'

const privateData = { authenticated: true }

function AttendanceJournal({ path, event }) {
  const attendees = useData(path + 'attendance/', privateData)
  const [marks, setMarks] = useState({})
  const { submit, busy, error } = useSubmit()
  const notify = useToast()
  const editable = !event.cancelled && new Date(event.starts_at_iso).getTime() <= Date.now()
  return <section className="page-stack">
    <h3>Журнал посещаемости</h3>
    {!editable && <p className="muted">{event.cancelled ? 'Тренировка отменена.' : 'Отметки доступны после начала занятия.'}</p>}
    <FormError error={error} />
    {errorText(error, 'marks') && <p className="field-error" role="alert">{errorText(error, 'marks')}</p>}
    <Resource resource={attendees} pending="Загружаем участников…">
      {rows => rows.length ? <form className="page-stack" onSubmit={e => {
        e.preventDefault()
        submit(async signal => {
          await request(path + 'attendance/', {
            method: 'PUT', authenticated: true, signal,
            body: { marks: Object.entries(marks).map(([id, value]) => ({ enrollment: Number(id), present: value === 'present' })) },
          })
          setMarks({})
          attendees.reload()
          notify('Посещаемость сохранена.')
        })
      }}>
        <DataTable label="Посещаемость" rows={rows} columns={[
          { label: 'Участник', render: row => row.name },
          { label: 'Отметка', render: row => {
            const saved = row.present === null ? '' : row.present ? 'present' : 'absent'
            return <select disabled={!editable || busy} aria-label={`Посещаемость · ${row.name}`}
              value={marks[row.id] ?? saved} onChange={e => {
                const value = e.target.value
                setMarks(previous => {
                  const next = { ...previous }
                  if (!value || value === saved) delete next[row.id]
                  else next[row.id] = value
                  return next
                })
              }}>
              <option value="" disabled={Boolean(saved)}>Без отметки</option>
              <option value="present">Присутствовал</option><option value="absent">Отсутствовал</option>
            </select>
          } },
        ]} />
        {editable && <div><button className="button button-primary" disabled={busy || !Object.keys(marks).length}>Сохранить отметки</button></div>}
      </form> : <Empty title="В группе пока нет подтверждённых участников" />}
    </Resource>
  </section>
}

function SessionDetails({ event, refresh, close }) {
  const path = `staff/groups/${event.group}/calendar/${encodeURIComponent(event.key)}/`
  const [moving, setMoving] = useState(false)
  const [confirm, setConfirm] = useState('')
  const { submit, busy, error } = useSubmit()
  const notify = useToast()
  const future = new Date(event.starts_at_iso).getTime() > Date.now()

  async function change(body, signal) {
    await request(path, { method: 'PUT', body, authenticated: true, signal })
    notify('Расписание обновлено.')
    refresh()
    close()
  }

  return <aside className="panel feature-panel page-stack">
    <header className="section-heading">
      <h2>{trainingLabel(event)}</h2>
      <button type="button" className="button button-outline" onClick={close}>Закрыть</button>
    </header>
    {event.cancelled && <span className="badge cancelled">Отменена</span>}
    {future && <div className="form-actions">
      <button type="button" className="button button-outline" onClick={() => setMoving(!moving)} aria-expanded={moving}>Перенести</button>
      {!event.cancelled && <button type="button" className="button button-outline" onClick={() => setConfirm('cancel')}>Отменить тренировку</button>}
      {event.changed && <button type="button" className="button button-outline" onClick={() => setConfirm('restore')}>Вернуть исходное расписание</button>}
    </div>}
    <FormError error={error} />
    {['date', 'starts_at', 'ends_at'].map(field => errorText(error, field) &&
      <p className="field-error" role="alert" key={field}>{errorText(error, field)}</p>)}
    {moving && <form className="calendar-controls" onSubmit={e => {
      e.preventDefault()
      const fields = Object.fromEntries(new FormData(e.currentTarget))
      submit(signal => change({ ...fields, action: 'move' }, signal))
    }}>
      <label className="field"><span>Дата</span><input type="date" name="date" min={today()} defaultValue={event.date} required /></label>
      <label className="field"><span>Начало</span><input type="time" name="starts_at" defaultValue={event.starts_at.slice(0, 5)} required /></label>
      <label className="field"><span>Окончание</span><input type="time" name="ends_at" defaultValue={event.ends_at.slice(0, 5)} required /></label>
      <button className="button button-primary" disabled={busy}>Сохранить перенос</button>
    </form>}
    <AttendanceJournal path={path} event={event} />
    {confirm && <ConfirmAction title={confirm === 'cancel' ? 'Отменить тренировку?' : 'Вернуть исходное расписание?'}
      confirmText={confirm === 'cancel' ? 'Отменить тренировку' : 'Восстановить'}
      onClose={() => setConfirm('')} onConfirm={signal => change({ action: confirm }, signal)}>
      Участники с подтверждёнными заявками получат уведомление.
    </ConfirmAction>}
  </aside>
}

function GroupCalendar({ group }) {
  const now = today()
  const calendar = useCalendar(group.starts_on > now ? group.starts_on : group.ends_on < now ? group.ends_on : now)
  const [session, setSession] = useState(null)
  const { start, end } = calendar
  const data = useData(`staff/groups/${group.id}/calendar/?start=${start}&end=${end}`, privateData)
  const selected = data.data?.find(event => event.key === session)
  return <>
    <div className="panel feature-panel"><CalendarControls calendar={calendar} /></div>
    <Resource resource={data} pending="Загружаем расписание…">
      {rows => rows.length ? <DataTable label="Тренировки" rows={rows.map(event => ({ ...event, id: event.key }))} columns={[
        { label: 'Дата и время', render: trainingLabel },
        { label: 'Площадка', render: row => row.venue },
        { label: 'Статус', render: row => row.cancelled ? <span className="badge cancelled">Отменена</span> :
          row.changed ? <span className="badge neutral">Перенесена</span> : 'По расписанию' },
        { label: 'Действие', render: row => <button type="button" className="text-button"
          aria-pressed={session === row.key} onClick={() => setSession(row.key)}>Открыть тренировку</button> },
      ]} /> : <Empty title="В этом периоде нет тренировок" />}
    </Resource>
    {selected && <SessionDetails key={selected.key} event={selected} refresh={data.reload} close={() => setSession(null)} />}
  </>
}

function GroupPicker({ groups }) {
  const [id, setId] = useState('')
  const selected = groups.find(group => String(group.id) === id) || groups[0]
  return <>
    <div className="list-controls"><label className="field"><span>Группа</span>
      <select value={selected.id} onChange={e => setId(e.target.value)}>
        {groups.map(group => <option value={group.id} key={group.id}>{group.section__name} · {group.name} ({group.starts_on})</option>)}
      </select>
    </label></div>
    <GroupCalendar key={selected.id} group={selected} />
  </>
}

export function StaffTraining({ back }) {
  const groups = useData('staff/groups/', privateData)
  return <section className="page-stack">
    <Link className="back-link" to={back}>← В кабинет</Link>
    <header className="page-heading"><h1>Тренировки и посещаемость</h1></header>
    <Resource resource={groups} pending="Загружаем группы…">
      {rows => rows.length ? <GroupPicker groups={rows} /> : <Empty title="Нет доступных групп" />}
    </Resource>
  </section>
}

export function StaffReports({ back, analytics = false }) {
  const [filters, setFilters] = useState('')
  const [dates, setDates] = useState({ start: '', end: '' })
  const [kind, setKind] = useState('participants')
  const groups = useData('staff/groups/', privateData)
  const sports = useData('sports/', { allPages: true })
  const params = new URLSearchParams(filters)
  if (analytics) params.set('analytics', '1')
  const data = useData('staff/reports/?' + params, privateData)
  const { submit, busy, error } = useSubmit()

  function applyFilters(form, range) {
    const fields = new FormData(form)
    if (range) {
      setDates(range)
      fields.set('start', range.start)
      fields.set('end', range.end)
    }
    setFilters(new URLSearchParams([...fields].filter(([, value]) => value)).toString())
  }

  return <section className="page-stack">
    <Link className="back-link" to={back}>← В кабинет</Link>
    <h1>{analytics ? 'Аналитика' : 'Статистика и выгрузка'}</h1>
    <form className="panel feature-panel calendar-controls" onSubmit={event => {
      event.preventDefault()
      applyFilters(event.currentTarget)
    }} onReset={() => {
      setDates({ start: '', end: '' })
      setFilters('')
    }}>
      <label className="field"><span>С даты</span><input type="date" name="start" value={dates.start}
        onChange={event => setDates({ ...dates, start: event.target.value })} /></label>
      <label className="field"><span>По дату</span><input type="date" name="end" value={dates.end}
        onChange={event => setDates({ ...dates, end: event.target.value })} /></label>
      <label className="field"><span>Вид спорта</span><select name="sport">
        <option value="">Все виды</option>
        {sports.data?.map(item => <option value={item.id} key={item.id}>{item.name}</option>)}
      </select></label>
      <label className="field"><span>Группа</span><select name="group">
        <option value="">Все группы</option>
        {groups.data?.map(item => <option value={item.id} key={item.id}>{item.section__name} · {item.name}</option>)}
      </select></label>
      <button className="button button-primary">Применить</button>
      <button className="button button-outline" type="reset">Сбросить</button>
      {analytics && <div className="form-actions analytics-presets" aria-label="Быстрый выбор периода">
        {[7, 30].map(days => <button key={days} className="button button-outline" type="button" onClick={event => {
          const end = today()
          applyFilters(event.currentTarget.form, { start: shiftDay(end, 1 - days), end })
        }}>Последние {days} дней</button>)}
      </div>}
    </form>
    <FormError error={groups.error || sports.error || error} />
    {errorText(data.error, 'end') && <p className="field-error" role="alert">{errorText(data.error, 'end')}</p>}
    <div className="panel feature-panel calendar-controls">
      <label className="field"><span>Таблица Excel</span><select value={kind} onChange={e => setKind(e.target.value)}>
        <option value="participants">Участники</option><option value="applications">Заявки</option><option value="attendance">Посещаемость</option>
      </select></label>
      <button className="button button-outline" type="button" disabled={busy || !data.data || Boolean(data.error)}
        onClick={() => submit(async signal => {
          const params = new URLSearchParams(filters)
          params.set('kind', kind)
          const blob = await request('staff/export/?' + params, { binary: true, authenticated: true, signal })
          signal.throwIfAborted()
          download(blob, kind + '.xlsx')
        })}>Скачать Excel</button>
    </div>
    <Resource resource={data} pending="Загружаем статистику…">
      {result => <>
        {analytics ? <ReportAnalytics report={result} /> : <>
          <dl className="statistics"><div><dt>Заявки за период</dt><dd>{result.requests}</dd></div></dl>
          <h2>Популярность секций</h2>
          <DataTable label="Популярность секций" rows={result.sections} columns={[
            { label: 'Секция', render: row => row.name }, { label: 'Заявки за период', render: row => row.requests },
          ]} />
        </>}
        <h2>Текущая загрузка групп</h2>
        <DataTable label="Загрузка групп" rows={result.groups} columns={[
          { label: 'Группа', render: row => <><strong>{row.name}</strong><small>{row.section__name}</small></> },
          { label: 'Занятые места', render: row => `${row.approved} из ${row.capacity} (${row.occupancy}%)` },
          { label: 'Заявки за период', render: row => row.requests },
          { label: 'Подтверждено из заявок за период', render: row => row.approved_requests },
        ]} />
      </>}
    </Resource>
  </section>
}
