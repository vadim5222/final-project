const apiBase = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api').replace(/\/$/, '')

export async function checkHealth(signal) {
  const response = await fetch(apiBase + '/health/', {
    headers: { Accept: 'application/json' },
    signal: AbortSignal.any([signal, AbortSignal.timeout(5000)]),
  })

  if (!response.ok || (await response.json())?.status !== 'ok') {
    throw new Error('Проверка API не пройдена')
  }
}
