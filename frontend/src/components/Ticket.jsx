import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { QRCodeSVG } from 'qrcode.react'
import { dateTime } from '../labels'
import useData from '../hooks/useData'
import Feedback from './Feedback'

export default function Ticket({ entry, event }) {
  const ticket = useData(!entry.checked_in_at && event.status === 'published'
    ? 'entries/' + entry.id + '/ticket/' : null)
  const qr = useRef(null)
  const { hash } = useLocation()
  const [failed, setFailed] = useState(false)
  const checked = entry.checked_in_at || ticket.data?.checked_in_at
  useEffect(() => {
    if (hash === '#ticket') document.getElementById('ticket')?.scrollIntoView?.({ block: 'center' })
  }, [hash, checked, ticket.data])
  if (checked) return <p id="ticket" className="checked">Присутствие отмечено · {dateTime(checked)}</p>
  if (event.status === 'finished') return null
  if (!ticket.data) return <Feedback query={ticket} />

  function download() {
    const source = new XMLSerializer().serializeToString(qr.current)
    const image = new Image()
    image.onload = () => {
      const canvas = document.createElement('canvas')
      canvas.width = canvas.height = 960
      canvas.getContext('2d').drawImage(image, 0, 0, 960, 960)
      const link = document.createElement('a')
      link.download = 'start-' + entry.id + '.png'
      link.href = canvas.toDataURL('image/png')
      link.click()
    }
    image.onerror = () => setFailed(true)
    image.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(source)
  }

  return (
    <article id="ticket" className="ticket" aria-label="Билет участника">
      <div>
        <p className="eyebrow">QR-билет · № {entry.id}</p>
        <h3>{entry.team || entry.applicant}</h3>
        <strong>{event.title}</strong>
        <p>{dateTime(event.starts_at)}</p>
        <p>{event.venue.name} · {event.venue.address}</p>
        <div className="links">
          <button className="button" onClick={download}>Скачать QR-код</button>
          <button className="text-link" onClick={ticket.reload}>Проверить отметку</button>
        </div>
        {failed && <p role="alert">Не удалось сохранить код. Покажите его с экрана.</p>}
      </div>
      <div className="ticket-code">
        <QRCodeSVG ref={qr} value={ticket.data.code} level="M" marginSize={4}
          size={188} title="QR-код для проверки билета" />
        <small>Покажите на входе</small>
      </div>
    </article>
  )
}
