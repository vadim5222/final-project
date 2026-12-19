import { Link } from 'react-router-dom'

export default function Home() {
  return (
    <section className="hero">
      <div className="hero-content">
        <h1>Запись в спортивные секции</h1>
        <p>Выберите секцию, найдите группу с удобным расписанием и отправьте заявку тренеру.</p>
        <Link className="button button-primary" to="/sections">Смотреть секции <span aria-hidden="true">→</span></Link>
      </div>
      <aside className="hero-aside" aria-labelledby="process-title">
        <h2 id="process-title">Как записаться</h2>
        <ol>
          <li>Выбрать секцию и группу</li>
          <li>Войти и подать заявку</li>
          <li>Посмотреть решение в своих записях</li>
        </ol>
      </aside>
    </section>
  )
}
