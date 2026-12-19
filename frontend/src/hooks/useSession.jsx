import { createContext, useContext, useEffect, useSyncExternalStore } from 'react'
import { beginSession, endSession, request, sessionId, subscribeSession } from '../api/client'
import useData from './useData'
import { useToast } from './useToasts'

const SessionContext = createContext(null)

export function SessionProvider({ children }) {
  const id = useSyncExternalStore(subscribeSession, sessionId)
  const profile = useData(id ? 'auth/me/' : null, { authenticated: true, version: id })
  const notify = useToast()

  useEffect(() => {
    function expired() {
      notify('Срок действия сеанса истёк. Войдите снова.')
    }
    window.addEventListener('forma:session-expired', expired)
    return () => window.removeEventListener('forma:session-expired', expired)
  }, [notify])

  async function signIn(credentials, { registered = false, signal } = {}) {
    const tokens = await request('auth/login/', { method: 'POST', body: credentials, signal })
    signal?.throwIfAborted()
    beginSession(tokens)
    notify(registered ? 'Аккаунт создан. Вы вошли в систему.' : 'Вы вошли в систему.')
  }

  function signOut() {
    endSession()
    notify('Вы вышли из аккаунта.')
  }

  return (
    <SessionContext.Provider value={{ id, profile, user: profile.data, signIn, signOut }}>
      {children}
    </SessionContext.Provider>
  )
}

export function useSession() {
  return useContext(SessionContext)
}
