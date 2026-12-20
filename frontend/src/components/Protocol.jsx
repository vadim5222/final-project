import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import useData from '../hooks/useData'
import useAction from '../hooks/useAction'
import { useSession } from '../hooks/useSession'
import { ActionError, FieldError } from './Forms'
import Feedback from './Feedback'
import DataTable from './DataTable'
import Bracket, { DrawButton } from './Bracket'

function PersonalResult({ entry, result }) {
  const [saved, setSaved] = useState(result)
  const action = useAction()
  const { notify } = useSession()
  async function submit(e) {
    e.preventDefault()
    const body = Object.fromEntries(new FormData(e.currentTarget))
    if (!body.performance.trim()) return action.invalid({ performance: 'Введите показатель.' })
    const updated = await action.send('entries/' + entry.id + '/result/', body, 'PUT')
    if (updated) {
      setSaved(updated)
      notify('Результат сохранён')
    }
  }

  return (
    <form className="compact" onSubmit={submit}>
      <strong>{entry.applicant}</strong>
      <label>Место
        <input type="number" name="place" required min="1" defaultValue={saved?.place} />
        <FieldError name="place" error={action.error} />
      </label>
      <label>Показатель
        <input name="performance" required maxLength="100" defaultValue={saved?.performance} />
        <FieldError name="performance" error={action.error} />
      </label>
      <button className="button outline" disabled={action.busy}>Сохранить</button>
      <ActionError error={action.error} />
    </form>
  )
}

function Matches({ event, teams, matches, reload }) {
  const [editing, setEditing] = useState(null)
  const { notify } = useSession()
  const action = useAction()

  async function submit(e) {
    e.preventDefault()
    const data = Object.fromEntries(new FormData(e.currentTarget))
    if (!editing && data.home_entry_id === data.away_entry_id) {
      return action.invalid({ away_entry_id: 'Выберите другую команду.' })
    }
    const result = editing
      ? await action.send('matches/' + editing.id + '/', data, 'PATCH')
      : await action.send('events/' + event.id + '/matches/', data)
    if (result) {
      notify('Счёт сохранён')
      reload()
    }
  }

  return (
    <>
      <DataTable items={matches} headers={['Хозяева', 'Счёт', 'Гости', 'Действие']}
        cells={match => [match.home, match.home_score + ' : ' + match.away_score, match.away,
          <button className="text-link" disabled={action.busy} onClick={() => { action.clear(); setEditing(match) }}>Изменить</button>]} />
      {teams.length < 2 ? <p className="notice">Для матча нужны две допущенные команды.</p> : (
        <form className="form-grid panel" key={editing?.id} onSubmit={submit}>
          {['home', 'away'].map(side => (
            <label key={side}>{side === 'home' ? 'Хозяева' : 'Гости'}
              {editing ? <strong>{editing[side]}</strong> : (
                <select required name={side + '_entry_id'} defaultValue="">
                  <option value="">Выберите команду</option>
                  {teams.map(team => <option value={team.id} key={team.id}>{team.team}</option>)}
                </select>
              )}
              <FieldError name={side + '_entry_id'} error={action.error} />
            </label>
          ))}
          {['home', 'away'].map(side => (
            <label key={side + '_score'}>{side === 'home' ? 'Очки хозяев' : 'Очки гостей'}
              <input required type="number" min="0" name={side + '_score'} defaultValue={editing?.[side + '_score']} />
              <FieldError name={side + '_score'} error={action.error} />
            </label>
          ))}
          <div className="links wide">
            <button className="button outline" disabled={action.busy}>{editing ? 'Сохранить счёт' : 'Добавить матч'}</button>
            {editing && <button type="button" disabled={action.busy} onClick={() => { action.clear(); setEditing(null) }}>Отмена</button>}
            <ActionError error={action.error} />
          </div>
        </form>
      )}
    </>
  )
}

export default function Protocol({ event, approved }) {
  const query = useData('events/' + event.id + '/results/')
  const [updated, setUpdated] = useState(null)
  const action = useAction()
  const navigate = useNavigate()
  const { notify } = useSession()
  if (!query.data) return <Feedback query={query} />
  const results = query.data.results
  const rounds = updated ?? query.data.bracket

  function onUpdate(next) {
    action.clear()
    setUpdated(next)
  }

  async function finish() {
    if (!window.confirm('Опубликовать протокол? После публикации изменить результаты нельзя.')) return
    if (await action.send('events/' + event.id + '/finish/', {})) {
      notify('Протокол опубликован')
      navigate('/events/' + event.id)
    }
  }

  return (
    <section className="protocol">
      <h2>Протокол</h2>
      {!approved.length && <p className="notice">Нет допущенных участников.</p>}
      {event.format === 'individual' && approved.map(entry =>
        <PersonalResult key={entry.id} entry={entry} result={results.find(r => r.entry_id === entry.id)} />)}
      {event.format === 'team' && (rounds.length
        ? <Bracket rounds={rounds} event={event} onUpdate={onUpdate} />
        : <>
          {!results.length && approved.length >= 2 && <DrawButton event={event} onUpdate={onUpdate} />}
          <h3>Матчи вручную</h3>
          <Matches event={event} teams={approved} matches={results} reload={query.reload} />
        </>)}
      <button className="button" disabled={action.busy || !approved.length} onClick={finish}>Опубликовать протокол</button>
      <ActionError error={action.error} />
    </section>
  )
}
