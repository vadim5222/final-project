import { useState } from 'react'
import { weekdays } from '../labels'

const datePart = date => date.toISOString().slice(0, 10)
const morning = day => new Date(day + 'T00:00:00Z')
const dateLabel = new Intl.DateTimeFormat('ru-RU', { month: 'long', year: 'numeric', timeZone: 'UTC' })
const dayLabel = new Intl.DateTimeFormat('ru-RU', { day: 'numeric', month: 'long', timeZone: 'UTC' })

export function today() {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Moscow', year: 'numeric', month: '2-digit', day: '2-digit' })
    .formatToParts(new Date())
  const values = Object.fromEntries(parts.map(({ type, value }) => [type, value]))
  return [values.year, values.month, values.day].join('-')
}

export function shiftDay(day, offset) {
  const date = morning(day)
  date.setUTCDate(date.getUTCDate() + offset)
  return datePart(date)
}

export function useCalendar(initialDay) {
  const [mode, setMode] = useState('week')
  const [day, setDay] = useState(initialDay || today)
  const date = morning(day)
  const monthStart = day.slice(0, 7) + '-01'
  const nextMonth = offset => datePart(new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + offset, 1)))
  const start = mode === 'month' ? monthStart : shiftDay(day, -((date.getUTCDay() + 6) % 7))
  const end = mode === 'month' ? shiftDay(nextMonth(1), -1) : shiftDay(start, 6)

  function step(offset) {
    setDay(mode === 'month' ? nextMonth(offset) : shiftDay(day, 7 * offset))
  }

  return { mode, setMode, day, setDay, start, end, step }
}

export function CalendarControls({ calendar }) {
  const { mode, setMode, day, setDay, start, end, step } = calendar
  return <div className="calendar-controls">
    <label className="field"><span>Вид</span>
      <select value={mode} onChange={event => setMode(event.target.value)}>
        <option value="week">Неделя</option><option value="month">Месяц</option>
      </select>
    </label>
    <label className="field"><span>Показать дату</span>
      <input type="date" value={day} min="1900-01-01" max="9998-12-31"
        onChange={event => {
          const value = event.target.value
          if (/^\d{4}-\d{2}-\d{2}$/.test(value) && value >= '1900-01-01' && value <= '9998-12-31') setDay(value)
        }} />
    </label>
    <div className="form-actions">
      <button type="button" className="button button-outline" aria-label="Предыдущий период" onClick={() => step(-1)}>←</button>
      <button type="button" className="button button-outline" onClick={() => setDay(today())}>Сегодня</button>
      <button type="button" className="button button-outline" aria-label="Следующий период" onClick={() => step(1)}>→</button>
    </div>
    <strong>{mode === 'month' ? dateLabel.format(morning(start)) :
      dayLabel.format(morning(start)) + ' — ' + dayLabel.format(morning(end))}</strong>
  </div>
}

export function trainingLabel(event) {
  return `${dayLabel.format(morning(event.date))}, ${event.starts_at.slice(0, 5)}–${event.ends_at.slice(0, 5)}`
}

export function download(blob, name) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function saveEvent(event) {
  const escape = value => value.replaceAll('\\', '\\\\').replace(/\r?\n/g, '\\n').replaceAll(',', '\\,').replaceAll(';', '\\;')
  const stamp = value => new Date(value).toISOString().replace(/[-:]|\.\d{3}/g, '')
  const lines = [
    'BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Forma//Training//RU', 'BEGIN:VEVENT',
    `UID:${event.group}-${event.key}@forma`, `DTSTAMP:${stamp(Date.now())}`,
    `DTSTART:${stamp(event.starts_at_iso)}`, `DTEND:${stamp(event.ends_at_iso)}`,
    `SUMMARY:${escape(event.section + ' · ' + event.group_name)}`,
    `LOCATION:${escape(event.venue + ', ' + event.address)}`, 'END:VEVENT', 'END:VCALENDAR',
  ]
  const encoder = new TextEncoder()
  const folded = lines.map(line => {
    let chunks = ''
    let size = 0
    for (const char of line) {
      const length = encoder.encode(char).length
      if (size + length > 75) {
        chunks += '\r\n '
        size = 1
      }
      chunks += char
      size += length
    }
    return chunks
  })
  download(new Blob([folded.join('\r\n') + '\r\n'], { type: 'text/calendar;charset=utf-8' }), 'training.ics')
}

export function CalendarGrid({ calendar, events }) {
  const days = []
  const byDay = new Map()
  events.forEach(event => {
    if (!byDay.has(event.date)) byDay.set(event.date, [])
    byDay.get(event.date).push(event)
  })
  for (let day = calendar.start; day <= calendar.end; day = shiftDay(day, 1)) days.push(day)
  const offset = (morning(calendar.start).getUTCDay() + 6) % 7

  return <>
    {!events.length && <p className="muted">В этом периоде нет тренировок по подтверждённым заявкам.</p>}
    <div className="calendar-grid">
      {weekdays.map(name => <div className="calendar-weekday" key={name}>{name}</div>)}
      {Array.from({ length: offset }, (_, i) => <div className="calendar-spacer" aria-hidden="true" key={i} />)}
      {days.map(day => <section key={day} className="calendar-day" aria-label={dayLabel.format(morning(day))}>
        <time dateTime={day} className="calendar-date">{dayLabel.format(morning(day))}</time>
        {byDay.get(day)?.map(event => (
          <article className="calendar-event" key={event.group + event.key}>
            <strong>{event.group_name}</strong>
            <span>{event.starts_at.slice(0, 5)}–{event.ends_at.slice(0, 5)}</span>
            <span>{event.venue}</span>
            <span className="muted">{event.participants.join(', ')}</span>
            {event.cancelled ? <span className="badge cancelled">Отменена</span> : <>
              {event.changed && <span className="badge neutral">Перенесена</span>}
              <button type="button" className="text-button" onClick={() => saveEvent(event)}>Добавить в календарь</button>
            </>}
          </article>
        ))}
      </section>)}
    </div>
  </>
}
