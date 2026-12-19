import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { Problem, Resource } from '../components/Feedback'
import { GroupForm, SectionForm } from '../components/ManagementForms'
import ScheduleEditor from '../components/ScheduleEditor'
import useData from '../hooks/useData'
import { positiveId } from '../labels'

export default function Editor() {
  const [params] = useSearchParams()
  const { state } = useLocation()
  const kind = params.get('kind') || 'section'
  const group = kind === 'group'
  const model = group ? 'groups' : 'sections'
  const titles = group ? { create: 'Новая группа', edit: 'Изменить группу' }
    : { create: 'Новая секция', edit: 'Изменить секцию' }
  const id = positiveId(params.get('id'))
  const record = useData(id ? `${model}/${id}/` : null, { authenticated: true })
  const back = '/management' + (state?.managementSearch ?? (group ? '?tab=groups' : ''))

  if ((params.has('id') && !id) || !['group', 'section'].includes(kind)) {
    return <><Link className="back-link" to="/management">← К управлению</Link><Problem error={{ status: 404 }} /></>
  }

  function form(item) {
    return (
      <>
        <section className="panel editor-panel">
          <Link className="back-link" to={back}>← К управлению</Link>
          <h1>{item ? titles.edit : titles.create}</h1>
          {group ? <GroupForm record={item} back={back} /> : <SectionForm record={item} back={back} />}
        </section>
        {group && item && <ScheduleEditor group={item.id} />}
      </>
    )
  }

  return (
    <div className="page-stack" key={model + (id || '')}>
      {id ? <Resource resource={record} pending="Загружаем данные для редактирования…">{form}</Resource> : form(null)}
    </div>
  )
}
