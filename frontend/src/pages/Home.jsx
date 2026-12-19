import { Link } from 'react-router-dom'

export default function Home() {
  return (
    <section className="hero">
      <div className="hero-content">
        <h1>Запись в спортивные секции</h1>
        <p>Найдите спортивную секцию, сравните расписание групп и проверьте наличие свободных мест.</p>
        <Link className="button button-primary" to="/sections">Смотреть секции <span aria-hidden="true">→</span></Link>
      </div>
      <aside className="hero-aside" aria-labelledby="process-title">
        <h2 id="process-title">Что есть в каталоге</h2>
        <ol>
          <li>Секции по виду спорта и уровню подготовки</li>
          <li>Расписание, площадки и тренеры групп</li>
          <li>Сроки набора и свободные места</li>
        </ol>
      </aside>
    </section>
  )
}
