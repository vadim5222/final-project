import { useEffect, useRef, useState } from 'react'

export default function useSubmit() {
  const active = useRef(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => () => active.current?.abort(), [])

  async function submit(action) {
    if (active.current) return
    const controller = new AbortController()
    active.current = controller
    setBusy(true)
    setError(null)
    try {
      await action(controller.signal)
    } catch (problem) {
      if (!controller.signal.aborted) setError(problem)
    } finally {
      active.current = null
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  return { busy, error, submit, clearError: () => setError(null) }
}
