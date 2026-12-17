import { Link, useSearchParams } from 'react-router-dom'
import EventList from '../components/EventList'
import Feedback from '../components/Feedback'
import Pagination from '../components/Pagination'
import useData from '../hooks/useData'
import { formats } from '../labels'

export default function Catalog() {
  const [params, setParams] = useSearchParams()
  const sports = useData('sports/', true)
  const filters = new URLSearchParams()
  for (const key of ['search', 'sport', 'format', 'ordering', 'page']) {
    if (params.get(key)) filters.set(key, params.get(key))
  }
  const events = useData('events/?' + filters)

  function apply(event) {
    event.preventDefault()
    const next = new URLSearchParams()
    for (const [name, value] of new FormData(event.currentTarget)) {
      if (value.trim()) next.set(name, value.trim())
    }
    setParams(next)
  }

  return (
    <>
      <h1>Соревнования</h1>
      <form className="filters" key={params.toString()} onSubmit={apply}>
        <label>Поиск
          <input type="search" name="search" placeholder="Название соревнования"
            maxLength="200" defaultValue={params.get('search') || ''} />
        </label>
        <label>Вид спорта
          <select name="sport" key={sports.data?.length} defaultValue={params.get('sport') || ''} disabled={!sports.data}>
            <option value="">Все виды</option>
            {sports.data?.map(s => <option value={s.id} key={s.id}>{s.name}</option>)}
          </select>
        </label>
        <label>Формат
          <select name="format" defaultValue={params.get('format') || ''}>
            <option value="">Все форматы</option>
            <option value="individual">{formats.individual}</option>
            <option value="team">{formats.team}</option>
          </select>
        </label>
        <label>Порядок
          <select name="ordering" defaultValue={params.get('ordering') || ''}>
            <option value="">Сначала ранние</option>
            <option value="-starts_at">Сначала поздние</option>
            <option value="title">От А до Я</option>
            <option value="-title">От Я до А</option>
          </select>
        </label>
        <button className="button" disabled={!sports.data}>Найти</button>
      </form>
      {sports.error && !events.error && <Feedback query={sports} />}
      <div className="summary">
        <span>{events.data && 'Найдено: ' + events.data.count}</span>
        {params.size > 0 && <Link className="text-link" to="/events">Сбросить фильтры</Link>}
      </div>
      <Feedback query={events} />
      {events.data && <EventList events={events.data.results}
        empty={params.size ? 'Ничего не найдено. Измените условия поиска.' : undefined} />}
      <Pagination data={events.data} />
    </>
  )
}
