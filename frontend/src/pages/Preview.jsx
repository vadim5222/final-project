import { Link, useSearchParams } from 'react-router-dom'

export function Preview({ title, description, to = '/', label = 'На главную' }) {
  return (
    <section className="preview">
      <p className="eyebrow">Раздел в разработке</p>
      <h1>{title}</h1>
      <p>{description}</p>
      <Link className="cta" to={to}>{label} →</Link>
    </section>
  )
}

export function Catalog() {
  const [params] = useSearchParams()
  const format = params.get('format')
  const title = format === 'team' ? 'Командные турниры'
    : format === 'individual' ? 'Индивидуальные старты' : 'Соревнования'
  return <Preview title={title} description="Здесь появится календарь с поиском и фильтрами по виду спорта и формату."
    to="/events/1" label="Макет карточки" />
}
