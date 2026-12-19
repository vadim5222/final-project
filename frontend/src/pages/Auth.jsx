import { useRef } from 'react'
import { Link, Navigate, useLocation, useSearchParams } from 'react-router-dom'
import { request } from '../api/client'
import { Loading, Problem } from '../components/Feedback'
import FormField, { errorText } from '../components/FormField'
import { useSession } from '../hooks/useSession'
import useSubmit from '../hooks/useSubmit'
import { roleHomes } from '../labels'

function AuthForm({ register }) {
  const { signIn } = useSession()
  const { error, busy, submit } = useSubmit()
  const createdUsername = useRef(null)

  function handleSubmit(event) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const credentials = { username: form.get('username').trim(), password: form.get('password') }
    submit(async signal => {
      if (register && createdUsername.current !== credentials.username) {
        await request('auth/register/', { method: 'POST', body: credentials, signal })
        createdUsername.current = credentials.username
      }
      await signIn(credentials, { registered: register, signal })
    })
  }

  return (
    <form className="form" onSubmit={handleSubmit}>
      {error && <p className="form-error" role="alert">{error.message}</p>}
      <FormField label="Логин" error={errorText(error, 'username')}>
        <input name="username" autoComplete="username" required maxLength={150} />
      </FormField>
      <FormField label="Пароль" error={errorText(error, 'password')}>
        <input name="password" type="password" autoComplete={register ? 'new-password' : 'current-password'}
          required minLength={register ? 8 : undefined} maxLength={register ? 128 : undefined} />
      </FormField>
      <button className="button button-primary" type="submit" disabled={busy}>
        {busy ? 'Проверяем…' : register ? 'Создать аккаунт' : 'Войти'}
      </button>
    </form>
  )
}

export default function Auth() {
  const [params] = useSearchParams()
  const location = useLocation()
  const { id, profile, user } = useSession()
  const register = params.get('mode') === 'register'
  const from = location.state?.from
  const target = typeof from === 'string' && from.startsWith('/') && !from.startsWith('//') ? from : null
  if (user) return <Navigate to={target || roleHomes[user.role] || '/sections'} replace />

  return (
    <section className="panel auth-panel">
      <h1>{register ? 'Регистрация' : 'Вход в систему'}</h1>
      {id ? (
        profile.error
          ? <Problem error={profile.error} onRetry={profile.reload} busy={profile.loading} />
          : <Loading>Открываем аккаунт…</Loading>
      ) : (
        <>
          {target && <p className="muted">Войдите, чтобы открыть запрошенный раздел.</p>}
          <AuthForm key={register ? 'register' : 'login'} register={register} />
          <p className="auth-switch">
            <Link to={register ? '/auth' : '/auth?mode=register'} state={location.state} replace>
              {register ? 'У меня уже есть аккаунт' : 'Создать аккаунт'}
            </Link>
          </p>
        </>
      )}
    </section>
  )
}
