import DataTable from './DataTable'
import Feedback from './Feedback'
import useData from '../hooks/useData'
import { dateTime, statuses } from '../labels'

export default function History({ entry }) {
  const history = useData('entries/' + entry.id + '/history/', true)
  return (
    <section>
      <h2>История · {entry.event}</h2>
      <Feedback query={history} />
      {history.data && <DataTable items={history.data}
        headers={['Дата', 'Автор', 'Статус', 'Причина']}
        cells={row => [dateTime(row.changed_at), row.actor.username, row.old_status ? statuses[row.old_status] + ' → ' + statuses[row.new_status] : statuses[row.new_status], row.reason || '—']} />}
    </section>
  )
}
