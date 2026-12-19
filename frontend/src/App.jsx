import { Link, NavLink, Route, Routes } from 'react-router-dom'
import ApiStatus from './components/ApiStatus'
import Admin from './pages/Admin'
import Auth from './pages/Auth'
import Catalog from './pages/Catalog'
import Coach from './pages/Coach'
import Editor from './pages/Editor'
import Home from './pages/Home'
import Profile from './pages/Profile'
import Section from './pages/Section'

export default function App() {
  return (
    <div className="layout">
      <header className="masthead">
        <div className="container masthead-inner">
          <Link className="brand" to="/" aria-label="Форма, главная">
            <span className="brand-mark" aria-hidden="true">Ф</span>
            Форма
          </Link>
          <nav className="navigation" aria-label="Основная навигация">
            <NavLink to="/sections">Секции</NavLink>
            <NavLink to="/enrollments">Мои записи</NavLink>
          </nav>
          <NavLink className="button button-outline" to="/auth">Войти</NavLink>
        </div>
      </header>

      <main className="container content">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/sections" element={<Catalog />} />
          <Route path="/sections/:id" element={<Section />} />
          <Route path="/auth" element={<Auth />} />
          <Route path="/enrollments" element={<Profile />} />
          <Route path="/coach" element={<Coach />} />
          <Route path="/management" element={<Admin />} />
          <Route path="/management/editor" element={<Editor />} />
          <Route path="*" element={
            <section className="preview">
              <h1>Страница не найдена</h1>
              <Link to="/">Вернуться на главную</Link>
            </section>
          } />
        </Routes>
      </main>

      <footer className="site-footer">
        <div className="container footer-inner">
          <nav className="footer-nav" aria-label="Рабочие разделы">
            <NavLink to="/coach">Тренерам</NavLink>
            <NavLink to="/management">Управление</NavLink>
          </nav>
          <ApiStatus />
        </div>
      </footer>
    </div>
  )
}
