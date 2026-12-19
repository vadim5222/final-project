export const roleLabels = {
  participant: 'Участник',
  coach: 'Тренер',
  admin: 'Администратор',
}

export const roleHomes = {
  participant: '/enrollments',
  coach: '/coach',
  admin: '/management',
}

export const levels = {
  beginner: 'Начинающие',
  intermediate: 'Продолжающие',
  advanced: 'Продвинутые',
}

export const enrollmentStatuses = {
  pending: 'На рассмотрении',
  approved: 'Подтверждена',
  rejected: 'Отклонена',
  cancelled: 'Отменена',
}

export const weekdays = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']

const date = new Intl.DateTimeFormat('ru-RU', { dateStyle: 'medium', timeZone: 'Europe/Moscow' })
const dateTime = new Intl.DateTimeFormat('ru-RU', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Moscow',
})

export function formatDate(value) {
  return date.format(new Date(value))
}

export function formatDateTime(value) {
  return dateTime.format(new Date(value))
}

export function positiveId(value) {
  if (!/^[1-9][0-9]*$/.test(value ?? '')) return null
  const number = Number(value)
  return Number.isSafeInteger(number) ? number : null
}
