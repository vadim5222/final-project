import { createContext, useContext, useEffect, useState } from 'react'
import { forgetSession, hasSession, signIn } from '../api/client'
import Feedback from '../components/Feedback'
import useData from './useData'

const Session = createContext(null)

export function useSession() {
  return useContext(Session)
}

export function SessionProvider({ children }) {
  const [signedIn, setSignedIn] = useState(hasSession)
  const [message, notify] = useState('')
  const profile = useData(signedIn ? 'auth/me/' : null)

  useEffect(() => {
    function expire() {
      setSignedIn(false)
      notify('Сеанс истёк. Войдите снова.')
    }
    window.addEventListener('session-expired', expire)
    return () => window.removeEventListener('session-expired', expire)
  }, [])

  useEffect(() => {
    if (!message) return
    const timer = setTimeout(() => notify(''), 4000)
    return () => clearTimeout(timer)
  }, [message])

  async function login(credentials, register) {
    await signIn(credentials, register)
    setSignedIn(true)
    notify(register ? 'Аккаунт создан' : 'Вход выполнен')
  }

  function logout() {
    forgetSession()
    setSignedIn(false)
    notify('Вы вышли из аккаунта')
  }

  if (signedIn && !profile.data) {
    return (
      <main className="container">
        <Feedback query={profile} />
        {profile.error && <button className="text-link" onClick={logout}>Продолжить как гость</button>}
      </main>
    )
  }

  return (
    <Session.Provider key={profile.data?.id || 'guest'} value={{ user: profile.data, login, logout, notify }}>
      {children}
      {message && <div role="status" className="toast">{message}</div>}
    </Session.Provider>
  )
}
