const apiBase = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api').replace(/\/$/, '')
const storageKey = 'forma.session'
const subscribers = new Set()
let sessionNumber = 0
let session = restoreSession()
let refreshJob

function restoreSession() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(storageKey))
    if (typeof saved?.access === 'string' && typeof saved?.refresh === 'string') {
      return { access: saved.access, refresh: saved.refresh, id: ++sessionNumber }
    }
  } catch {
    // The session is optional when storage is disabled or unreadable.
  }
  return null
}

function persistSession() {
  try {
    if (session) {
      const { access, refresh } = session
      sessionStorage.setItem(storageKey, JSON.stringify({ access, refresh }))
    } else {
      sessionStorage.removeItem(storageKey)
    }
  } catch {
    // The same tab can still use the in-memory session.
  }
}

export function subscribeSession(listener) {
  subscribers.add(listener)
  return () => subscribers.delete(listener)
}

export function sessionId() {
  return session?.id ?? null
}

export function beginSession({ access, refresh }) {
  if (!access || !refresh) throw new ApiError('Сервер не вернул данные для входа.')
  session = { access, refresh, id: ++sessionNumber }
  persistSession()
  subscribers.forEach(listener => listener())
}

export function endSession({ expectedId = session?.id, expired = false } = {}) {
  if (!session || session.id !== expectedId) return
  session = null
  persistSession()
  subscribers.forEach(listener => listener())
  if (expired) window.dispatchEvent(new Event('forma:session-expired'))
}

export class ApiError extends Error {
  constructor(message, { status = 0, code, fields } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.fields = fields
    this.retryable = status === 0 || status >= 500
  }
}

async function send(path, { method = 'GET', body, signal, access, binary = false } = {}) {
  const headers = { Accept: 'application/json' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (access) headers.Authorization = 'Bearer ' + access
  const timeout = AbortSignal.timeout(6000)
  const requestSignal = signal ? AbortSignal.any([signal, timeout]) : timeout
  try {
    const response = await fetch(apiBase + '/' + path, {
      method, headers, signal: requestSignal,
      body: body === undefined ? undefined : JSON.stringify(body),
    })
    if (response.status === 204) return null
    if (response.ok && binary) return await response.blob()
    const json = response.headers.get('Content-Type')?.includes('application/json')
      ? await response.json()
      : null
    if (!response.ok) {
      throw new ApiError(json?.detail || 'Сервер не смог обработать запрос.', {
        status: response.status, code: json?.code, fields: json?.fields,
      })
    }
    if (json === null) throw new ApiError('Сервер вернул неожиданный ответ.')
    return json
  } catch (error) {
    if (signal?.aborted || error instanceof ApiError) throw error
    throw new ApiError('Нет связи с сервером. Проверьте подключение и повторите попытку.')
  }
}

async function refreshSession(snapshot) {
  if (!refreshJob || refreshJob.id !== snapshot.id) {
    const job = { id: snapshot.id }
    job.promise = send('auth/refresh/', { method: 'POST', body: { refresh: snapshot.refresh } })
      .then(({ access }) => {
        if (!access) throw new ApiError('Сервер не вернул данные для входа.')
        if (session?.id === job.id) {
          session = { ...session, access }
          persistSession()
        }
      })
      .catch(error => {
        if (error.status === 401 || error.status === 403) {
          endSession({ expectedId: job.id, expired: true })
        }
        throw error
      })
      .finally(() => {
        if (refreshJob === job) refreshJob = null
      })
    refreshJob = job
  }
  return refreshJob.promise
}

export async function request(path, { authenticated = false, ...options } = {}) {
  const snapshot = authenticated ? session : null
  try {
    return await send(path, { ...options, access: snapshot?.access })
  } catch (error) {
    if (error.status !== 401 || !snapshot || session?.id !== snapshot.id || options.signal?.aborted) {
      throw error
    }
  }

  if (session.access === snapshot.access) await refreshSession(snapshot)
  options.signal?.throwIfAborted()
  if (session?.id !== snapshot.id) throw new ApiError('Войдите в систему.', { status: 401 })
  try {
    return await send(path, { ...options, access: session.access })
  } catch (error) {
    if (error.status === 401) endSession({ expectedId: snapshot.id, expired: true })
    throw error
  }
}

export async function requestAll(path, options) {
  const separator = path.includes('?') ? '&' : '?'
  const items = []
  for (let page = 1; ; page += 1) {
    const result = await request(path + separator + 'page=' + page, options)
    items.push(...result.results)
    if (!result.next) return items
  }
}
