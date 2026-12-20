import { useState } from 'react'
import { Link } from 'react-router-dom'
import useAction from '../hooks/useAction'
import useData from '../hooks/useData'
import { useSession } from '../hooks/useSession'
import { statuses } from '../labels'
import { ActionError, FieldError, NameForm } from './Forms'
import Feedback from './Feedback'
import History from './History'
import Ticket from './Ticket'

function Apply({ event, refresh }) {
  const teamEvent = event.format === 'team'
  const teams = useData(teamEvent ? 'teams/' : null, true)
  const [team, setTeam] = useState('')
  const action = useAction()
  const { notify } = useSession()

  async function submit(e) {
    e.preventDefault()
    const body = teamEvent ? { team_id: team } : {}
    if (await action.send('events/' + event.id + '/entries/', body)) {
      notify('Заявка отправлена')
      refresh()
    }
  }

  return (
    <section className="participation">
      <h2>Участие</h2>
      {teamEvent && <NameForm label="Создать команду" path="teams/" onSave={item => {
        setTeam(String(item.id))
        teams.reload()
      }} />}
      {teamEvent && <Feedback query={teams} />}
      <form className="compact" onSubmit={submit}>
        {teamEvent && <label>Моя команда
          <select name="team_id" value={team} onChange={e => setTeam(e.target.value)} required>
            <option value="">Выберите команду</option>
            {teams.data?.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
          <FieldError error={action.error} name="team_id" />
        </label>}
        <button className="button" disabled={action.busy || (teamEvent && !teams.data?.length)}>Подать заявку</button>
        <ActionError error={action.error} />
      </form>
    </section>
  )
}

export default function Participation({ event, refresh }) {
  const entries = useData('entries/', true)
  const action = useAction()
  const { notify } = useSession()
  if (!entries.data) return <Feedback query={entries} />
  const entry = entries.data.find(row => row.event_id === event.id)
  const open = event.status === 'published' && Date.parse(event.deadline) > Date.now()

  async function withdraw() {
    if (!window.confirm('Отозвать заявку? Повторная подача невозможна.')) return
    if (await action.send('entries/' + entry.id + '/withdraw/', {})) {
      notify('Заявка отозвана')
      entries.reload()
    }
  }

  if (!entry) {
    return open && event.available > 0 ? <Apply event={event} refresh={entries.reload} /> : null
  }

  return (
    <>
      <section>
        <div className="section-head">
          <h2>Моя заявка{entry.team && ' · ' + entry.team}</h2>
          <strong className={'badge ' + entry.status}>{statuses[entry.status]}</strong>
        </div>
        {entry.status === 'approved' && <Ticket entry={entry} event={event} />}
        <div className="links">
          <Link className="text-link" to="/profile">Мой кабинет</Link>
          {entry.status === 'pending' && <button className="text-link" onClick={refresh}>Обновить статус</button>}
          {open && entry.status === 'pending' &&
            <button className="text-link danger" disabled={action.busy} onClick={withdraw}>Отозвать заявку</button>}
        </div>
        <ActionError error={action.error} />
      </section>
      <History entry={entry} />
    </>
  )
}
