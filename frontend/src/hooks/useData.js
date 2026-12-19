import { useCallback, useEffect, useState } from 'react'
import { request, requestAll } from '../api/client'

const initial = { data: null, error: null, loading: true }
const inactive = { ...initial, loading: false }

export default function useData(path, { authenticated = false, allPages = false, version = '' } = {}) {
  const key = JSON.stringify([path, authenticated, allPages, version])
  const [result, setResult] = useState(null)
  const [attempt, setAttempt] = useState(0)
  const reload = useCallback(() => setAttempt(value => value + 1), [])
  const current = path ? (result?.key === key ? result : initial) : inactive

  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    const load = allPages ? requestAll : request
    setResult(previous => ({
      ...(previous?.key === key ? previous : initial), key, loading: true,
    }))
    load(path, { authenticated, signal: controller.signal }).then(
      data => {
        if (!controller.signal.aborted) setResult({ key, data, error: null, loading: false })
      },
      error => {
        if (!controller.signal.aborted) {
          setResult(previous => ({
            key, error, loading: false,
            data: [401, 403, 404].includes(error.status) ? null : previous?.data ?? null,
          }))
        }
      },
    )
    return () => controller.abort()
  }, [path, key, authenticated, allPages, attempt])

  useEffect(() => {
    if (!current.error?.retryable || current.loading) return
    const timer = window.setTimeout(reload, 3500)
    window.addEventListener('online', reload)
    return () => {
      window.clearTimeout(timer)
      window.removeEventListener('online', reload)
    }
  }, [current.error, current.loading, reload])

  return { ...current, reload }
}
