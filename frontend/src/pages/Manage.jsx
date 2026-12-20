import { useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import useData from '../hooks/useData'
import useAction from '../hooks/useAction'
import { useSession } from '../hooks/useSession'
import { dateTime, statuses } from '../labels'
import Feedback, { Problem } from '../components/Feedback'
import { ActionError, FieldError } from '../components/Forms'
import DataTable from '../components/DataTable'
import History from '../components/History'
import Protocol from '../components/Protocol'
import Attendance, { MarkButton } from '../components/Attendance'

function Decision({ entry, available, refresh }) {
  const [rejecting, setRejecting] = useState(false)
  const { notify } = useSession()
  const action = useAction()

  async function decide(choice, reason = '') {
    const body = choice === 'reject' ? { reason } : {}
    const result = await action.send('entries/' + entry.id + '/' + choice + '/', body)
    if (result) {
      notify('Заявка ' + statuses[result.status].toLowerCase())
      refresh()
    }
  }

  function reject(e) {
    e.preventDefault()
    const reason = e.currentTarget.elements.reason.value.trim()
    if (!reason) return action.invalid({ reason: 'Укажите причину отказа.' })
    decide('reject', reason)
  }

  return (
    <div className="panel">
      <div className="section-head">
        <h3>{entry.applicant} · {entry.team || 'Личный зачёт'}</h3>
        <strong className={'badge ' + entry.status}>{statuses[entry.status]}</strong>
      </div>
      <p>Подана {dateTime(entry.created_at)}</p>
      {entry.status === 'pending' && !rejecting && (
        <div className="links">
          <button className="button" disabled={action.busy || available < 1} onClick={() => decide('approve')}>
            {available > 0 ? 'Одобрить' : 'Мест нет'}
          </button>
          <button className="text-link danger" disabled={action.busy}
            onClick={() => { action.clear(); setRejecting(true) }}>Отклонить</button>
        </div>
      )}
      {rejecting && (
        <form className="compact" onSubmit={reject}>
          <label>Причина отказа
            <input name="reason" required />
            <FieldError name="reason" error={action.error} />
          </label>
          <button className="button" disabled={action.busy}>Подтвердить отказ</button>
          <button type="button" disabled={action.busy} onClick={() => { action.clear(); setRejecting(false) }}>Отмена</button>
        </form>
      )}
      <ActionError error={action.error} />
      <History entry={entry} />
    </div>
  )
}

function Queue({ event, refresh }) {
  const [params, setParams] = useSearchParams()
  const [marks, setMarks] = useState({})
  const entries = useData('events/' + event.id + '/entries/', true)
  if (!entries.data) return <Feedback query={entries} />

  function onMarked(entry) {
    setMarks(previous => ({ ...previous, [entry.id]: entry.checked_in_at }))
  }
  const all = entries.data.map(row => marks[row.id] ? { ...row, checked_in_at: marks[row.id] } : row)
  const filter = params.get('status') || ''
  const rows = all.filter(row => !filter || row.status === filter)
  const selected = all.find(row => String(row.id) === params.get('entry'))
  const started = Date.parse(event.starts_at) <= Date.now()

  function select(entry) {
    const next = new URLSearchParams(params)
    if (selected === entry) next.delete('entry')
    else next.set('entry', entry.id)
    setParams(next, { replace: true })
  }

  return (
    <>
      <Attendance event={event} entries={all} onMarked={onMarked} />
      {started && event.status === 'published' &&
        <Protocol event={event} approved={all.filter(row => row.status === 'approved')} />}
      {!started && event.format === 'team' && event.status === 'published' &&
        <p className="notice">После начала турнира здесь можно провести жеребьёвку или внести матчи вручную.</p>}
      <section className="queue">
        <div className="section-head">
          <div className="links">
            <h2>Заявки · {rows.length}</h2>
            <button className="text-link" onClick={refresh}>Обновить</button>
          </div>
          <label className="queue-filter">Статус
            <select value={filter} onChange={e => setParams(e.target.value ? { status: e.target.value } : {})}>
              <option value="">Все заявки</option>
              {Object.entries(statuses).map(([key, text]) => <option key={key} value={key}>{text}</option>)}
            </select>
          </label>
        </div>
        {selected && <Decision key={selected.id} entry={selected} available={event.available} refresh={refresh} />}
        <DataTable items={rows} empty="Заявок с такими условиями нет."
          headers={['Участник', 'Команда', 'Дата подачи', 'Статус', 'Присутствие', 'Заявка']}
          cells={entry => [
            entry.applicant, entry.team || 'Личный зачёт', dateTime(entry.created_at),
            <strong className={'badge ' + entry.status}>{statuses[entry.status]}</strong>,
            <MarkButton entry={entry} onMarked={onMarked} />,
            <button className="text-link" onClick={() => select(entry)}>{selected === entry ? 'Скрыть' : 'Открыть'}</button>,
          ]} />
      </section>
    </>
  )
}

export default function Manage() {
  const { id } = useParams()
  const { user } = useSession()
  const valid = /^[1-9]\d*$/.test(id) && Number.isSafeInteger(Number(id))
  const query = useData(valid ? 'events/' + id + '/' : null)
  if (!valid) return <Problem status={404} message="Соревнование не найдено." />
  if (!query.data) return <Feedback query={query} />
  const event = query.data
  if (user.role !== 'admin' && user.id !== event.organizer_id) {
    return <Problem status={403} message="Это соревнование другого организатора." />
  }

  return (
    <>
      <Link to={'/events/' + id} className="back">← К соревнованию</Link>
      <div className="queue-head">
        <p>{event.sport.name} · {dateTime(event.starts_at)}</p>
        <h1>{event.title}</h1>
        <strong>Допущено {event.capacity - event.available} из {event.capacity} · Свободно {event.available}</strong>
      </div>
      {event.status === 'draft' ? <p>Сначала опубликуйте соревнование.</p> : <Queue event={event} refresh={query.reload} />}
    </>
  )
}
