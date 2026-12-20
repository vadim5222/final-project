import { useEffect, useEffectEvent, useRef, useState } from 'react'
import useAction from '../hooks/useAction'
import { dateTime } from '../labels'
import { FormError } from './Feedback'

function decode(read, source, width, height, canvas) {
  const scale = Math.min(1, 1200 / Math.max(width, height))
  canvas.width = Math.round(width * scale)
  canvas.height = Math.round(height * scale)
  const context = canvas.getContext('2d', { willReadFrequently: true })
  context.drawImage(source, 0, 0, canvas.width, canvas.height)
  const image = context.getImageData(0, 0, canvas.width, canvas.height)
  return read(image.data, image.width, image.height)?.data
}

function Camera({ onCode, onClose }) {
  const video = useRef(null)
  const found = useEffectEvent(onCode)
  const [error, setError] = useState('')
  useEffect(() => {
    let stream, timer, stopped = false
    const canvas = document.createElement('canvas')
    async function start() {
      try {
        const { default: read } = await import('jsqr')
        if (stopped) return
        stream = await navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: 'environment' } })
        if (stopped) return stream.getTracks().forEach(track => track.stop())
        const player = video.current
        player.srcObject = stream
        await player.play()
        if (stopped) return
        timer = setInterval(() => {
          if (!player.videoWidth || player.readyState < 2) return
          const code = decode(read, player, player.videoWidth, player.videoHeight, canvas)
          if (code) {
            clearInterval(timer)
            found(code)
          }
        }, 250)
      } catch {
        stream?.getTracks().forEach(track => track.stop())
        if (!stopped) setError('Камера недоступна. Проверьте разрешение и HTTPS или загрузите фото билета.')
      }
    }
    start()
    return () => {
      stopped = true
      clearInterval(timer)
      stream?.getTracks().forEach(track => track.stop())
    }
  }, [])

  return <div className="camera">
    {error ? <p role="alert" className="error">{error}</p> : <video ref={video} muted playsInline />}
    <button className="text-link" onClick={onClose}>Закрыть камеру</button>
  </div>
}

export default function Attendance({ event, entries, onMarked }) {
  const [camera, setCamera] = useState(false)
  const [reading, setReading] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const file = useRef(null)
  const action = useAction()
  const approved = entries.filter(row => row.status === 'approved')
  const count = approved.filter(row => row.checked_in_at).length

  function clear() {
    setError('')
    setMessage('')
    action.clear()
  }

  async function check(code) {
    setCamera(false)
    clear()
    const result = await action.send('events/' + event.id + '/check-in/', { code })
    if (result) {
      onMarked(result)
      setMessage('На месте · ' + (result.team || result.applicant) + ' · ' + dateTime(result.checked_in_at))
    }
  }

  async function scanFile(e) {
    const image = e.target.files[0]
    if (!image) return
    e.target.value = ''
    clear()
    setCamera(false)
    setReading(true)
    let bitmap
    try {
      const { default: read } = await import('jsqr')
      bitmap = await createImageBitmap(image)
      const code = decode(read, bitmap, bitmap.width, bitmap.height, document.createElement('canvas'))
      if (!code) throw new Error()
      await check(code)
    } catch {
      setError('Не удалось прочитать QR-код. Выберите более чёткое изображение.')
    } finally {
      bitmap?.close()
      setReading(false)
    }
  }

  return <section className="attendance">
    <div className="section-head">
      <h2>Присутствие</h2>
      <strong>На месте {count} из {approved.length}</strong>
    </div>
    {event.status === 'published' && approved.length > 0 && <>
      <div className="links">
        <button className="button" disabled={camera || action.busy || reading}
          onClick={() => { clear(); setCamera(true) }}>Сканировать QR-код</button>
        <button className="text-link" disabled={action.busy || reading}
          onClick={() => file.current.click()}>Загрузить фото билета</button>
        <input ref={file} type="file" accept="image/*" hidden onChange={scanFile} />
      </div>
      {camera && <Camera onCode={check} onClose={() => setCamera(false)} />}
      {(action.busy || reading) && <p role="status">Проверяем билет…</p>}
      {message && <p className="checked" role="status">{message}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      <FormError error={action.error} />
    </>}
  </section>
}

export function MarkButton({ entry, onMarked }) {
  const action = useAction()
  if (entry.status !== 'approved') return '—'
  if (entry.checked_in_at) return <strong>На месте<small>{dateTime(entry.checked_in_at)}</small></strong>
  if (entry.event_status === 'finished') return 'Без отметки'

  async function mark() {
    if (!window.confirm('Отметить присутствие «' + (entry.team || entry.applicant) + '»?')) return
    const updated = await action.send('events/' + entry.event_id + '/check-in/', { entry_id: entry.id })
    if (updated) onMarked(updated)
  }
  return <div>
    <button className="text-link" onClick={mark} disabled={action.busy}>Отметить</button>
    <FormError error={action.error} />
  </div>
}
