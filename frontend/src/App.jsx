import { Link, NavLink, Route, Routes } from 'react-router-dom'
import Home from './pages/Home'
import { Catalog, Preview } from './pages/Preview'
import ApiStatus from './components/ApiStatus'

export default function App() {
  return (
    <>
      <header>
        <Link className="brand" to="/" aria-label="Старт, главная">
          <img width="40" height="36" src="/start.svg" alt="" />Старт
        </Link>
        <nav aria-label="Разделы">
          <NavLink to="/events" end>Соревнования</NavLink>
          <NavLink to="/profile">Мой кабинет</NavLink>
          <NavLink to="/organizer">Организатору</NavLink>
          <NavLink to="/admin">Управление</NavLink>
        </nav>
        <Link className="login" to="/auth">Войти</Link>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/auth" element={<Preview title="Вход и регистрация" description="Здесь можно будет войти в свой аккаунт или создать профиль участника." />} />
          <Route path="/events" element={<Catalog />} />
          <Route path="/events/:id" element={<Preview title="Карточка соревнования" description="Здесь будут условия участия, подача заявки и итоговый протокол." />} />
          <Route path="/profile" element={<Preview title="Мой кабинет" description="Здесь появятся ваши команды, заявки и решения организаторов." />} />
          <Route path="/organizer" element={<Preview title="Кабинет организатора" description="Здесь можно будет публиковать старты, рассматривать заявки и вести протокол." to="/organizer/editor" label="Редактор соревнования" />} />
          <Route path="/organizer/editor" element={<Preview title="Редактор соревнования" description="Здесь можно будет указать формат, площадку, сроки и лимит мест." />} />
          <Route path="/admin" element={<Preview title="Управление платформой" description="Здесь администратор сможет управлять площадками, видами спорта и ролями." />} />
          <Route path="*" element={<Preview title="Страница не найдена" description="Проверьте адрес или вернитесь на главную." />} />
        </Routes>
      </main>
      <footer>
        <span>Старт · Спортивные мероприятия</span>
        <ApiStatus />
      </footer>
    </>
  )
}
