import { Link } from 'react-router-dom'

function Format({ type, title, description, children }) {
  return (
    <Link className={'format ' + type} to={'/events?format=' + type}>
      <svg className="icon" width="56" height="56" viewBox="0 0 32 32" aria-hidden="true"
        fill="none" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round">
        {children}
      </svg>
      <div>
        <h3>{title}</h3>
        <p>{description}</p>
      </div>
      <span className="arrow" aria-hidden="true">↗</span>
    </Link>
  )
}

export default function Home() {
  return (
    <>
      <section className="hero">
        <div>
          <p className="eyebrow">Календарь соревнований</p>
          <h1>Найди свой<br />старт</h1>
          <Link className="cta" to="/events">Все соревнования <span aria-hidden="true">→</span></Link>
        </div>
      </section>
      <section className="formats">
        <h2>Форматы соревнований</h2>
        <div className="cards">
          <Format type="individual" title="Индивидуальные старты" description="Забеги, заплывы и другие личные зачёты">
            <circle cx="21" cy="5" r="2.5" />
            <path d="m6 13 5-5 7 3 4 5 6-2M18 11l-5 8 7 3-2 7M14 18l-5 7H3" />
          </Format>
          <Format type="team" title="Командные турниры" description="Футбол, волейбол и другие командные игры">
            <path d="M11 4a5 5 0 0 0 10 0l6 2 3 8-6 2v12H8V16l-6-2 3-8zM8 16v-4m16 4v-4M14 15h5l-4 7" />
          </Format>
        </div>
      </section>
    </>
  )
}
