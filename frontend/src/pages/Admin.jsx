import { useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { request } from '../api/client'
import ConfirmAction from '../components/ConfirmAction'
import DataTable from '../components/DataTable'
import { Empty, Resource } from '../components/Feedback'
import Pagination from '../components/Pagination'
import VenueForm from '../components/VenueForm'
import useData from '../hooks/useData'
import { useToast } from '../hooks/useToasts'
import { levels, positiveId, roleLabels } from '../labels'

const tabs = {
  sections: {
    label: 'Секции',
    path: 'sections/?visibility=all',
    columns: [
      { label: 'Название', render: row => row.is_published ? <Link to={`/sections/${row.id}`}>{row.name}</Link> : row.name },
      { label: 'Вид спорта', render: row => row.sport.name },
      { label: 'Публикация', render: row => <span className={`badge ${row.is_published ? 'approved' : 'neutral'}`}>
        {row.is_published ? 'Опубликована' : 'Черновик'}
      </span> },
    ],
  },
  groups: {
    label: 'Группы',
    path: 'groups/?visibility=all',
    columns: [
      { label: 'Группа', render: row => <><strong>{row.name}</strong><small>{row.section.name}</small></> },
      { label: 'Уровень', render: row => levels[row.level] },
      { label: 'Тренер', render: row => row.coach.username },
      { label: 'Площадка', render: row => row.venue.name },
      { label: 'Свободно', render: row => `${row.spots_available} из ${row.capacity}` },
    ],
  },
  sports: {
    label: 'Виды спорта',
    path: 'sports/?',
    columns: [{ label: 'Название', render: row => row.name }],
  },
  venues: {
    label: 'Площадки',
    path: 'venues/?',
    columns: [
      { label: 'Название', render: row => row.name },
      { label: 'Адрес', render: row => row.address },
    ],
  },
  users: {
    label: 'Пользователи',
    path: 'users/?',
    columns: [
      { label: 'Логин', render: row => row.username },
      { label: 'Роль', render: row => roleLabels[row.role] || 'Роль не назначена' },
    ],
  },
}

function Statistics({ statistics }) {
  return (
    <Resource resource={statistics} pending="Загружаем статистику…">
      {data => (
        <dl className="statistics">
          <div><dt>Секции</dt><dd>{data.sections.total}</dd></div>
          <div><dt>Группы</dt><dd>{data.groups}</dd></div>
          <div><dt>Заявки</dt><dd>{data.enrollments.total}</dd></div>
          <div><dt>На рассмотрении</dt><dd>{data.enrollments.pending}</dd></div>
        </dl>
      )}
    </Resource>
  )
}

export default function Admin() {
  const [params, setParams] = useSearchParams()
  const { search } = useLocation()
  const [removing, setRemoving] = useState(null)
  const [addingVenue, setAddingVenue] = useState(false)
  const notify = useToast()
  const requested = params.get('tab')
  const selected = Object.hasOwn(tabs, requested) ? requested : 'sections'
  const tab = tabs[selected]
  const page = positiveId(params.get('page')) || 1
  const separator = tab.path.endsWith('?') ? '' : '&'
  const data = useData(tab.path + separator + 'page=' + page, { authenticated: true })
  const statistics = useData('stats/', { authenticated: true })
  const editable = selected === 'sections' || selected === 'groups'
  const group = selected === 'groups'
  const subject = group ? 'группу' : 'секцию'
  const editorState = { managementSearch: search }

  function editor(id) {
    const query = new URLSearchParams()
    if (group) query.set('kind', 'group')
    if (id) query.set('id', id)
    return '/management/editor' + (query.size ? '?' + query.toString() : '')
  }

  function pageParams(value) {
    const result = new URLSearchParams()
    if (selected !== 'sections') result.set('tab', selected)
    if (value > 1) result.set('page', value)
    setParams(result)
  }

  async function remove(signal) {
    await request(`${removing.model}/${removing.id}/`, { method: 'DELETE', authenticated: true, signal })
    signal.throwIfAborted()
    notify(removing.model === 'groups' ? 'Группа удалена.' : 'Секция удалена.')
    setRemoving(null)
    statistics.reload()
    if (selected === removing.model && page > 1 && data.data?.results.length === 1) pageParams(page - 1)
    else data.reload()
  }

  const columns = editable ? [...tab.columns, {
    label: 'Действия',
    render: row => <div className="table-actions">
      <Link to={editor(row.id)} state={editorState} aria-label={`Изменить «${row.name}»`}>Изменить</Link>
      <button type="button" className="text-button delete-action" aria-label={`Удалить «${row.name}»`}
        onClick={() => setRemoving({ id: row.id, name: row.name, model: selected, subject })}>Удалить</button>
    </div>,
  }] : tab.columns

  return (
    <section className="page-stack">
      <header className="page-heading heading-with-action">
        <div><h1>Управление секциями</h1><p>Каталог, тренировочные группы, справочники и пользователи.</p></div>
        {editable && <Link className="button button-primary" to={editor()} state={editorState}>Добавить {subject}</Link>}
        {selected === 'venues' && !addingVenue && <button className="button button-primary" type="button"
          onClick={() => setAddingVenue(true)}>Добавить площадку</button>}
      </header>
      <nav className="form-actions" aria-label="Инструменты администратора">
        <Link className="button button-outline" to="/management/training">Тренировки и посещаемость</Link>
        <Link className="button button-outline" to="/management/reports">Аналитика и Excel</Link>
      </nav>
      <Statistics statistics={statistics} />
      <nav className="management-tabs" aria-label="Разделы управления">
        {Object.entries(tabs).map(([name, item]) => <Link key={name}
          to={name === 'sections' ? '/management' : '?tab=' + name}
          onClick={() => { if (name !== 'venues') setAddingVenue(false) }}
          aria-current={name === selected ? 'page' : undefined}>{item.label}</Link>)}
      </nav>
      {selected === 'venues' && addingVenue && <VenueForm onClose={() => setAddingVenue(false)}
        onSaved={venue => {
          setAddingVenue(false)
          data.reload()
          notify(`Площадка «${venue.name}» добавлена.`)
        }} />}
      <Resource resource={data} pending={`Загружаем раздел «${tab.label}»…`}>
        {result => result.results.length ? (
          <>
            <DataTable label={tab.label} columns={columns} rows={result.results} />
            <Pagination data={result} page={page} onChange={pageParams} label="Страницы раздела управления" />
          </>
        ) : <Empty title="В этом разделе пока нет записей" />}
      </Resource>
      {removing && <ConfirmAction title={`Удалить ${removing.subject}?`} confirmText="Удалить"
        onClose={() => setRemoving(null)} onConfirm={remove}>
        Удалить «{removing.name}» из каталога?
      </ConfirmAction>}
    </section>
  )
}
