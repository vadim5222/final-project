import { useEffect, useState } from 'react'
import { getAll, request } from '../api/client'

export default function useData(path, allPages = false) {
  const [result, setResult] = useState({})
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!path) {
      setResult({})
      return
    }
    const controller = new AbortController()
    const { signal } = controller
    let timer

    function retry() {
      setAttempt(n => n + 1)
    }

    async function load() {
      try {
        const data = allPages ? await getAll(path, signal) : await request(path, { signal })
        if (!signal.aborted) setResult({ path, data })
      } catch (error) {
        if (signal.aborted) return
        setResult({ path, error })
        if (!error.status || error.status >= 500) {
          timer = setTimeout(retry, 5000)
          window.addEventListener('online', retry)
        }
      }
    }

    load()
    return () => {
      controller.abort()
      clearTimeout(timer)
      window.removeEventListener('online', retry)
    }
  }, [path, allPages, attempt])

  function reload() {
    setResult({})
    setAttempt(n => n + 1)
  }

  // Не показываем предыдущую страницу, пока загружается новый адрес.
  const current = result.path === path ? result : {}
  return { data: current.data, error: current.error, reload }
}
