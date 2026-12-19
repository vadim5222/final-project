import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Empty, Loading, Problem, Resource } from '../components/Feedback'
import Pagination from '../components/Pagination'
import useData from '../hooks/useData'
import { levels, positiveId } from '../labels'

const filterNames = ['search', 'sport', 'level', 'ordering']

function CatalogFilters({ initial, sports, onSearch }) {
  const [values, setValues] = useState(initial)
  function change(event) {
    const { name, value } = event.target
    setValues(current => ({ ...current, [name]: value }))
  }

  function submit(event) {
    event.preventDefault()
    onSearch({ ...values, search: values.search.trim() })
  }

  return (
    <form className="panel filter-panel" onSubmit={submit} aria-label="Фильтры каталога">
      <label className="field">
        <span>Поиск по названию</span>
        <input name="search" type="search" value={values.search} onChange={change}
          placeholder="Например, плавание" maxLength={200} />
      </label>
      <label className="field">
        <span>Вид спорта</span>
        <select name="sport" value={values.sport} onChange={change}>
          <option value="">Все виды</option>
          {sports.data?.map(sport => <option key={sport.id} value={sport.id}>{sport.name}</option>)}
        </select>
      </label>
      <label className="field">
        <span>Уровень подготовки</span>
        <select name="level" value={values.level} onChange={change}>
          <option value="">Все уровни</option>
          {Object.entries(levels).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
        </select>
      </label>
      <label className="field">
        <span>Сортировка</span>
        <select name="ordering" value={values.ordering} onChange={change}>
          <option value="">По названию</option>
          <option value="-name">По названию, Я–А</option>
          <option value="starts_on">Ближайшие сезоны</option>
          <option value="-starts_on">Поздние сезоны</option>
        </select>
      </label>
      <div className="filter-actions">
        <button className="button button-primary" type="submit">Найти секции</button>
        {Object.values(values).some(Boolean) &&
          <button type="button" className="button button-plain" onClick={() => {
            setValues({ search: '', sport: '', level: '', ordering: '' })
            onSearch({})
          }}>Сбросить</button>}
      </div>
      {!sports.data && !sports.error && sports.loading && <Loading>Загружаем виды спорта…</Loading>}
      {sports.error && <Problem error={sports.error} onRetry={sports.reload} busy={sports.loading} />}
    </form>
  )
}

function SectionCard({ section, search }) {
  return (
    <article className="panel section-card">
      <span className="category">{section.sport.name}</span>
      <h2>{section.name}</h2>
      {section.description && <p>{section.description}</p>}
      <Link to={`/sections/${section.id}`} state={{ catalogSearch: search }} className="card-link"
        aria-label={`Открыть секцию «${section.name}»`}>
        Открыть секцию <span aria-hidden="true">→</span>
      </Link>
    </article>
  )
}

export default function Catalog() {
  const [params, setParams] = useSearchParams()
  const filters = Object.fromEntries(filterNames.map(name => [name, params.get(name) || '']))
  const filterKey = JSON.stringify(filters)
  const page = positiveId(params.get('page')) || 1
  const query = new URLSearchParams(Object.entries(filters).filter(([, value]) => value))
  if (page > 1) query.set('page', page)
  const search = query.size ? '?' + query.toString() : ''
  const sections = useData('sections/' + search)
  const sports = useData('sports/', { allPages: true })

  function searchBy(values) {
    setParams(new URLSearchParams(Object.entries(values).filter(([, value]) => value)))
  }

  function openPage(number) {
    setParams(current => {
      const next = new URLSearchParams(current)
      if (number === 1) next.delete('page')
      else next.set('page', number)
      return next
    })
  }

  return (
    <section className="page-stack">
      <header className="page-heading">
        <h1>Спортивные секции</h1>
        <p>Подберите направление и найдите группу по уровню подготовки.</p>
      </header>
      <CatalogFilters key={filterKey} initial={filters} sports={sports} onSearch={searchBy} />
      {sections.error?.status === 404 && page > 1 && <button className="button button-outline"
        onClick={() => openPage(1)}>К первой странице</button>}
      <Resource resource={sections} pending="Загружаем секции…">
        {data => data.results.length ? (
          <>
            <p className="result-count" aria-live="polite">Найдено секций · {data.count}</p>
            <div className="card-grid">{data.results.map(section =>
              <SectionCard key={section.id} section={section} search={search} />)}</div>
            <Pagination data={data} page={page} onChange={openPage} label="Страницы каталога" />
          </>
        ) : <Empty title="Секции не найдены">
          <p>{query.size ? 'Измените запрос или сбросьте фильтры.' : 'Опубликованные секции появятся в каталоге.'}</p>
        </Empty>}
      </Resource>
    </section>
  )
}
