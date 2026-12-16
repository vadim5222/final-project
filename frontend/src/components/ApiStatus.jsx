import { useEffect, useState } from 'react'
import { checkHealth } from '../api/health'

const labels = {
  loading: 'Проверяем связь с API…',
  online: 'API подключён',
  offline: 'API недоступен',
}

export default function ApiStatus() {
  const [status, setStatus] = useState('loading')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const timeout = setTimeout(() => controller.abort(), 5000)
    let active = true
    checkHealth(controller.signal)
      .then(() => { if (active) setStatus('online') })
      .catch(() => { if (active) setStatus('offline') })
      .finally(() => clearTimeout(timeout))
    return () => {
      active = false
      clearTimeout(timeout)
      controller.abort()
    }
  }, [attempt])

  return (
    <button className={'health ' + status} aria-live="polite" title="Проверить связь с API"
      disabled={status === 'loading'} onClick={() => {
        setStatus('loading')
        setAttempt(attempt + 1)
      }}>
      {labels[status]}
      <svg viewBox="0 0 24 24" aria-hidden="true" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2">
        <path d="M20 10a8 8 0 1 0-1 6M20 4v6h-6" />
      </svg>
    </button>
  )
}
