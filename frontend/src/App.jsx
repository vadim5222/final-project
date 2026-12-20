import { useEffect } from 'react'
import { Link, Navigate, NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import ApiStatus from './components/ApiStatus'
import { Problem } from './components/Feedback'
import { SessionProvider, useSession } from './hooks/useSession'
import { roles } from './labels'
import Admin from './pages/Admin'
import Analytics from './pages/Analytics'
import Auth from './pages/Auth'
import Catalog from './pages/Catalog'
import Editor from './pages/Editor'
import EventDetails from './pages/EventDetails'
import Home from './pages/Home'
import Locations from './pages/Locations'
import Manage from './pages/Manage'
import Organizer from './pages/Organizer'
import Profile from './pages/Profile'

function Header() {
  const { user, logout } = useSession()
  const navigate = useNavigate()

  function exit() {
    logout()
    navigate('/')
  }

  return (
    <header className="container">
      <Link to="/" className="brand" aria-label="Старт, главная">
        <img src="/start.svg" alt="" width="42" height="32" />Старт
      </Link>
      <nav aria-label="Разделы">
        <NavLink to="/">Главная</NavLink>
        <NavLink to="/events">Соревнования</NavLink>
        <NavLink to="/venues">Карта</NavLink>
        {!user && <Link to="/auth">Мой кабинет</Link>}
        {user?.role === 'participant' && <NavLink to="/profile">Мой кабинет</NavLink>}
        {user && user.role !== 'participant' && <NavLink to="/organizer">Мои старты</NavLink>}
        {user && user.role !== 'participant' && <NavLink to="/analytics">Аналитика</NavLink>}
        {user?.role === 'admin' && <NavLink to="/admin">Управление</NavLink>}
      </nav>
      {user ? (
        <div className="account">
          <div><strong>{user.username}</strong><small>{roles[user.role]}</small></div>
          <button className="button outline" onClick={exit}>Выйти</button>
        </div>
      ) : <Link className="button outline" to="/auth">Войти <span aria-hidden="true">↗</span></Link>}
    </header>
  )
}

function Private({ allowed, children }) {
  const { user } = useSession()
  const location = useLocation()
  if (!user) return <Navigate to="/auth" replace state={{ from: location.pathname + location.search }} />
  if (!allowed.includes(user.role)) {
    return <Problem status={403} message="У вашей роли нет доступа к этому разделу." />
  }
  return children
}

const managers = ['organizer', 'admin']

export default function App() {
  const { pathname, search } = useLocation()
  const scrollKey = pathname === '/venues' ? pathname : pathname + search
  useEffect(() => { window.scrollTo(0, 0) }, [scrollKey])

  return (
    <SessionProvider>
      <Header />
      <main className="container">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/auth" element={<Auth />} />
          <Route path="/events" element={<Catalog />} />
          <Route path="/venues" element={<Locations />} />
          <Route path="/analytics" element={<Private allowed={managers}><Analytics /></Private>} />
          <Route path="/events/:id" element={<EventDetails />} />
          <Route path="/events/:id/manage" element={<Private allowed={managers}><Manage /></Private>} />
          <Route path="/profile" element={<Private allowed={['participant']}><Profile /></Private>} />
          <Route path="/organizer" element={<Private allowed={managers}><Organizer /></Private>} />
          <Route path="/organizer/editor" element={<Private allowed={managers}><Editor /></Private>} />
          <Route path="/admin" element={<Private allowed={['admin']}><Admin /></Private>} />
          <Route path="*" element={<Problem status={404} message="Проверьте адрес страницы." />} />
        </Routes>
      </main>
      <footer className="container">
        <span>Старт · Спортивные соревнования</span>
        <ApiStatus />
      </footer>
    </SessionProvider>
  )
}
