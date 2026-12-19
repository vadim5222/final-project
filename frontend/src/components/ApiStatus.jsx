import { useEffect, useState } from 'react'
import { checkHealth } from '../api/client'

const labels = {
  checking: 'Проверяем связь…',
  online: 'API подключён',
  offline: 'API недоступен',
}

export default function ApiStatus() {
  const [status, setStatus] = useState('checking')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    checkHealth(controller.signal).then(
      () => {
        if (!controller.signal.aborted) setStatus('online')
      },
      () => {
        if (!controller.signal.aborted) setStatus('offline')
      },
    )

    return () => controller.abort()
  }, [attempt])

  function retry() {
    setStatus('checking')
    setAttempt(value => value + 1)
  }

  return (
    <div className="api-check">
      <span className={`api-status ${status}`} role="status">{labels[status]}</span>
      <button type="button" className="retry" disabled={status === 'checking'} onClick={retry}>
        Проверить
      </button>
    </div>
  )
}
