import { useRef, useState } from 'react'
import { request } from '../api/client'

export default function useAction() {
  const locked = useRef(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  function invalid(fields) {
    setError({ fields, message: 'Проверьте поля.' })
  }

  async function send(path, body, method = 'POST') {
    if (locked.current) return
    locked.current = true
    setBusy(true)
    setError(null)
    try {
      const result = await request(path, { method, body })
      return result ?? true // DELETE возвращает 204 без тела.
    } catch (error) {
      setError(error)
    } finally {
      locked.current = false
      setBusy(false)
    }
  }

  return { busy, error, send, invalid, clear: () => setError(null) }
}
