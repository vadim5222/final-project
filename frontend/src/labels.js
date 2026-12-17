export const roles = {
  participant: 'Участник',
  organizer: 'Организатор',
  admin: 'Администратор',
}

export const formats = { individual: 'Личный', team: 'Командный' }

export const statuses = {
  pending: 'На рассмотрении',
  approved: 'Одобрена',
  rejected: 'Отклонена',
  withdrawn: 'Отозвана',
  expired: 'Срок истёк',
}

export function eventStatus(event) {
  if (event.status === 'draft') return 'Черновик'
  if (event.status === 'finished') return 'Завершено'
  if (Date.parse(event.deadline) <= Date.now()) return 'Приём закрыт'
  return event.available > 0 ? 'Регистрация открыта' : 'Мест нет'
}

export function datePart(value, options) {
  return new Date(value).toLocaleString('ru-RU', { timeZone: 'Europe/Moscow', ...options })
}

export function dateTime(value) {
  return datePart(value, { dateStyle: 'long', timeStyle: 'short' }) + ' мск'
}
