import { useEffect, useRef } from 'react'
import { Link, Navigate, NavLink, Outlet, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import ApiStatus from './components/ApiStatus'
import { Loading, Problem } from './components/Feedback'
import { SessionProvider, useSession } from './hooks/useSession'
import { ToastProvider } from './hooks/useToasts'
import { roleHomes, roleLabels } from './labels'
import Admin from './pages/Admin'
import Auth from './pages/Auth'
import Catalog from './pages/Catalog'
import Coach from './pages/Coach'
import Editor from './pages/Editor'
import Home from './pages/Home'
import Profile from './pages/Profile'
import Section from './pages/Section'
import { Family, Favorites, Notices, ParticipantCalendar } from './pages/ParticipantTools'
import { StaffReports, StaffTraining } from './pages/StaffTools'
import Venues from './pages/Venues'

const roleNavigation = {
  participant: 'Мои записи',
  coach: 'Очередь тренера',
  admin: 'Управление',
}

function Header() {
  const { id, user, signOut } = useSession()
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const leaving = useRef(false)

  useEffect(() => {
    if (leaving.current && pathname === '/') {
      leaving.current = false
      signOut()
    }
  }, [pathname, signOut])

  function leave() {
    if (pathname === '/') {
      signOut()
    } else {
      // Let the public route render before clearing the protected session.
      leaving.current = true
      navigate('/', { replace: true })
    }
  }

  return (
    <header className="masthead">
      <div className="container masthead-inner">
        <Link className="brand" to="/" aria-label="Форма, главная">
          <span className="brand-mark" aria-hidden="true">Ф</span>
          Форма
        </Link>
        <nav className="navigation" aria-label="Основная навигация">
          <NavLink to="/" end>Главная</NavLink>
          <NavLink to="/sections">Секции</NavLink>
          <NavLink to="/venues">Карта площадок</NavLink>
          {roleHomes[user?.role] && <NavLink to={roleHomes[user.role]}>{roleNavigation[user.role]}</NavLink>}
        </nav>
        {id ? (
          <div className="account">
            {user && <div className="account-name">
              <strong title={user.username}>{user.username}</strong>
              <small>{roleLabels[user.role] || 'Пользователь'}</small>
            </div>}
            <button type="button" className="button button-outline" onClick={leave}>Выйти</button>
          </div>
        ) : <NavLink className="button button-outline" to="/auth">Войти</NavLink>}
      </div>
    </header>
  )
}

function RequireRole({ role }) {
  const { id, user, profile } = useSession()
  const location = useLocation()
  if (!id) {
    return <Navigate to="/auth" replace state={{ from: location.pathname + location.search }} />
  }
  if (!user) {
    return profile.error
      ? <Problem error={profile.error} onRetry={profile.reload} busy={profile.loading} />
      : <Loading>Проверяем вход…</Loading>
  }
  if (user.role !== role) {
    return (
      <section className="panel route-message">
        <h1>Доступ закрыт</h1>
        <p>У вашей роли нет доступа к этому разделу.</p>
        <Link to={roleHomes[user.role] || '/sections'}>Перейти в доступный раздел</Link>
      </section>
    )
  }
  return <Outlet />
}

function ParticipantLayout() {
  return <div className="page-stack">
    <nav className="management-tabs" aria-label="Личный кабинет">
      <NavLink to="/enrollments" end>Заявки</NavLink>
      <NavLink to="/enrollments/calendar">Календарь</NavLink>
      <NavLink to="/enrollments/notifications">Уведомления</NavLink>
      <NavLink to="/enrollments/favorites">Избранное</NavLink>
      <NavLink to="/enrollments/family">Семья</NavLink>
    </nav>
    <Outlet />
  </div>
}

function Layout() {
  const { pathname } = useLocation()
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname])

  return (
    <div className="layout">
      <a className="skip-link" href="#content">К содержанию</a>
      <Header />
      <main id="content" className="container content" tabIndex={-1}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/sections" element={<Catalog />} />
          <Route path="/sections/:id" element={<Section />} />
          <Route path="/venues" element={<Venues />} />
          <Route path="/auth" element={<Auth />} />
          <Route element={<RequireRole role="participant" />}>
            <Route path="/enrollments" element={<ParticipantLayout />}>
              <Route index element={<Profile />} />
              <Route path="calendar" element={<ParticipantCalendar />} />
              <Route path="notifications" element={<Notices />} />
              <Route path="favorites" element={<Favorites />} />
              <Route path="family" element={<Family />} />
            </Route>
          </Route>
          <Route element={<RequireRole role="coach" />}>
            <Route path="/coach" element={<Coach />} />
            <Route path="/coach/training" element={<StaffTraining back="/coach" />} />
            <Route path="/coach/reports" element={<StaffReports back="/coach" />} />
          </Route>
          <Route element={<RequireRole role="admin" />}>
            <Route path="/management" element={<Admin />} />
            <Route path="/management/editor" element={<Editor />} />
            <Route path="/management/training" element={<StaffTraining back="/management" />} />
            <Route path="/management/reports" element={<StaffReports back="/management" analytics />} />
          </Route>
          <Route path="*" element={
            <section className="panel route-message">
              <h1>Страница не найдена</h1>
              <Link to="/">Вернуться на главную</Link>
            </section>
          } />
        </Routes>
      </main>
      <footer className="site-footer">
        <div className="container footer-inner">
          <Link className="footer-brand" to="/">Форма · Спортивные секции</Link>
          <ApiStatus />
        </div>
      </footer>
    </div>
  )
}

export default function App() {
  return <ToastProvider><SessionProvider><Layout /></SessionProvider></ToastProvider>
}
