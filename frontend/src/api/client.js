export const apiBase = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api').replace(/\/$/, '')
const storage = window.sessionStorage
let refreshing = null

export function hasSession() {
  return Boolean(storage.getItem('start.refresh'))
}

export function forgetSession() {
  storage.removeItem('start.access')
  storage.removeItem('start.refresh')
}

async function send(path, body, access, signal, method) {
  const headers = { Accept: 'application/json' }
  if (access) headers.Authorization = 'Bearer ' + access
  if (body) headers['Content-Type'] = 'application/json'

  const timeout = AbortSignal.timeout(10000)
  let response
  try {
    response = await fetch(apiBase + '/' + path, {
      method: method || (body ? 'POST' : 'GET'),
      headers,
      body: JSON.stringify(body),
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    })
  } catch (error) {
    if (signal?.aborted) throw error
    throw new Error('Нет связи с сервером. Проверьте подключение.')
  }

  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (!response.ok || !data) {
    const error = new Error(data?.detail || 'Сервер временно недоступен.')
    if (!response.ok) error.status = response.status
    error.fields = data?.fields
    throw error
  }
  return data
}

export async function signIn(credentials, register) {
  if (register) await send('auth/register/', credentials)
  const tokens = await send('auth/login/', credentials)
  storage.setItem('start.access', tokens.access)
  storage.setItem('start.refresh', tokens.refresh)
}

async function refreshAccess(refresh) {
  const tokens = await send('auth/refresh/', { refresh })
  if (storage.getItem('start.refresh') === refresh) {
    storage.setItem('start.access', tokens.access)
  }
}

export async function request(path, { body, signal, method } = {}) {
  const access = storage.getItem('start.access')
  const refresh = storage.getItem('start.refresh')
  try {
    return await send(path, body, access, signal, method)
  } catch (error) {
    if (error.status !== 401 || !refresh || signal?.aborted) throw error
  }

  // Несколько запросов могут получить 401 одновременно. Обновляем токен один раз.
  try {
    if (access === storage.getItem('start.access')) {
      if (!refreshing) refreshing = refreshAccess(refresh).finally(() => { refreshing = null })
      await refreshing
    }
    if (refresh !== storage.getItem('start.refresh')) throw new Error('Сеанс изменился.')
    return await send(path, body, storage.getItem('start.access'), signal, method)
  } catch (error) {
    if (error.status === 401 && refresh === storage.getItem('start.refresh')) {
      forgetSession()
      window.dispatchEvent(new window.Event('session-expired'))
    }
    throw error
  }
}

// У справочников может быть несколько страниц. Запросы всегда идут на наш API.
export async function getAll(path, signal) {
  const items = []
  let page = 1
  let data
  do {
    data = await request(path + '?page=' + page, { signal })
    items.push(...data.results)
    page++
  } while (data.next)
  return items
}
