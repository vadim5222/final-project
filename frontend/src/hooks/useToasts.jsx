import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'

const ToastContext = createContext(null)

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])
  const lastId = useRef(0)
  const timers = useRef(new Map())

  const dismiss = useCallback(id => {
    window.clearTimeout(timers.current.get(id))
    timers.current.delete(id)
    setToasts(items => items.filter(item => item.id !== id))
  }, [])

  const notify = useCallback(message => {
    const id = ++lastId.current
    setToasts(items => [...items, { id, message }])
    timers.current.set(id, window.setTimeout(() => dismiss(id), 5000))
  }, [dismiss])

  useEffect(() => {
    const activeTimers = timers.current
    return () => {
      activeTimers.forEach(timer => window.clearTimeout(timer))
      activeTimers.clear()
    }
  }, [])

  return (
    <ToastContext.Provider value={notify}>
      {children}
      <div className="toast-stack" role="status" aria-live="polite">
        {toasts.map(({ id, message }) => (
          <div className="toast" key={id}>
            <span>{message}</span>
            <button type="button" className="toast-close" aria-label="Закрыть уведомление"
              onClick={() => dismiss(id)}>×</button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}

export function useToast() {
  return useContext(ToastContext)
}
