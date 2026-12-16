const baseUrl = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api').replace(/\/$/, '')

export async function checkHealth(signal) {
  const response = await fetch(baseUrl + '/health/', {
    headers: { Accept: 'application/json' },
    cache: 'no-store',
    signal,
  })
  if (!response.ok || (await response.json()).status !== 'ok') {
    throw new Error('API недоступен')
  }
}
