import { useSearchParams } from 'react-router-dom'
import DataTable from '../components/DataTable'
import Feedback from '../components/Feedback'
import Pagination from '../components/Pagination'
import useData from '../hooks/useData'
import Venues from '../components/Venues'
import { NameForm, ActionError } from '../components/Forms'
import useAction from '../hooks/useAction'
import { useSession } from '../hooks/useSession'
import { roles } from '../labels'

function UserRole({ user, reload }) {
  const action = useAction()
  const { notify } = useSession()
  if (user.role === 'admin') return roles.admin

  async function change() {
    const role = user.role === 'participant' ? 'organizer' : 'participant'
    if (!window.confirm('Изменить роль ' + user.username + ' на «' + roles[role] + '»?')) return
    if (await action.send('users/' + user.id + '/role/', { role })) {
      notify('Роль изменена')
      reload()
    }
  }

  return (
    <div className="role-choice">
      {roles[user.role]}
      <button className="text-link" disabled={action.busy} onClick={change}>
        {user.role === 'participant' ? 'Назначить организатором' : 'Сделать участником'}
      </button>
      <ActionError error={action.error} />
    </div>
  )
}

export default function Admin() {
  const [params] = useSearchParams()
  const page = params.get('page') || '1'
  const stats = useData('stats/')
  const users = useData('users/?page=' + encodeURIComponent(page))
  const sports = useData('sports/', true)

  return (
    <>
      <h1>Управление</h1>
      <Feedback query={stats} />
      {stats.data && <dl className="totals">
        <div><dt>Пользователи</dt><dd>{stats.data.users}</dd></div>
        <div><dt>Соревнования</dt><dd>{stats.data.events.total}</dd></div>
        <div><dt>Заявки</dt><dd>{stats.data.entries.total}</dd></div>
        <div><dt>Команды</dt><dd>{stats.data.teams}</dd></div>
      </dl>}
      <section>
        <h2>Пользователи</h2>
        <Feedback query={users} />
        {users.data && <DataTable items={users.data.results} headers={['Логин', 'Роль']}
          cells={u => [u.username, <UserRole user={u} reload={users.reload} />]} />}
        <Pagination data={users.data} />
      </section>
      <Venues />
      <section>
        <div className="section-head">
          <h2>Виды спорта</h2>
          <NameForm label="Добавить вид спорта" path="sports/" onSave={sports.reload} />
        </div>
        <Feedback query={sports} />
        {sports.data && <p>{sports.data.map(s => s.name).join(' · ') || 'Справочник пуст.'}</p>}
      </section>
    </>
  )
}
