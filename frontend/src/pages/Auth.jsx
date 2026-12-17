import { useState } from 'react'
import { Link, Navigate, useLocation, useSearchParams } from 'react-router-dom'
import { FormError } from '../components/Feedback'
import { useSession } from '../hooks/useSession'

const cabinet = { participant: '/profile', organizer: '/organizer', admin: '/admin' }

export default function Auth() {
  const { user, login } = useSession()
  const { state } = useLocation()
  const [params] = useSearchParams()
  const register = params.get('mode') === 'register'
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  if (user) return <Navigate to={state?.from || cabinet[user.role]} replace />

  async function submit(event) {
    event.preventDefault()
    const { username, password } = event.currentTarget.elements
    setBusy(true)
    setError(null)
    try {
      await login({ username: username.value.trim(), password: password.value }, register)
    } catch (error) {
      setError(error.status === 401 ? new Error('Неверный логин или пароль.') : error)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="auth">
      <h1>{register ? 'Регистрация' : 'Вход'}</h1>
      <form className="stack" onSubmit={submit} key={register}>
        <label>Логин
          <input name="username" autoComplete="username" maxLength="150" required />
        </label>
        <label>Пароль
          <input name="password" type="password" autoComplete={register ? 'new-password' : 'current-password'}
            maxLength="128" required />
          {register && <small>Не менее 8 символов. Используйте буквы и цифры.</small>}
        </label>
        <FormError error={error} />
        <button className="button" disabled={busy}>
          {busy ? 'Отправляем…' : register ? 'Создать аккаунт участника' : 'Войти'}
        </button>
      </form>
      <Link className="text-link" state={state} onClick={() => setError(null)}
        to={register ? '/auth' : '/auth?mode=register'}>
        {register ? 'Уже есть аккаунт? Войти' : 'Зарегистрироваться'}
      </Link>
    </section>
  )
}
