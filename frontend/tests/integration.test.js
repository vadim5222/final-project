import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { randomBytes } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import { createInterface } from 'node:readline'
import { before, after, test } from 'node:test'
import { setTimeout as delay } from 'node:timers/promises'
import { JSDOM } from 'jsdom'

const password = randomBytes(24).toString('hex')
const http = globalThis.fetch
const client = 'http://127.0.0.1:5173'
let server, output, api, html, entry, dom
let build = 0
let refreshCount = 0

before(async () => {
  const python = process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python'
  server = spawn('../backend/.venv/' + python, ['../backend/server/check_frontend.py'], {
    env: { ...process.env, TEST_PASSWORD: password },
    stdio: ['pipe', 'pipe', 'inherit'],
  })
  output = createInterface({ input: server.stdout })[Symbol.asyncIterator]()
  const port = (await output.next()).value
  assert.ok(Number(port), 'Не запустился тестовый Django')
  api = 'http://127.0.0.1:' + port
  html = await readFile('dist/index.html', 'utf8')
  entry = html.match(/src="(\/assets\/[^"]+\.js)"/)[1]

  // Все запросы сборки направляем в одноразовую БД, включая POST.
  globalThis.fetch = (url, options) => {
    const { pathname, search } = new URL(url, client)
    if (pathname === '/api/auth/refresh/') refreshCount++
    return http(api + pathname + search, options)
  }
})

function closePage() {
  if (!dom) return
  window.dispatchEvent(new window.PageTransitionEvent('pagehide'))
  window.close()
}

after(() => {
  closePage()
  server?.stdin.end()
  globalThis.fetch = http
})

function find(selector) {
  return document.querySelector(selector)
}

async function waitFor(check, message) {
  const end = Date.now() + 7000
  while (!check() && Date.now() < end) await delay(25)
  assert.ok(check(), message || document.body.textContent.slice(0, 400))
}

function shows(text) {
  return waitFor(() => document.body.textContent.includes(text), 'Не найден текст «' + text + '»')
}

async function open(path, keepSession = false) {
  const tokens = keepSession ? { ...window.sessionStorage } : {}
  closePage()
  dom = new JSDOM(html, { url: client + path })
  globalThis.window = dom.window
  window.scrollTo = () => {}
  window.confirm = () => true
  Object.assign(window.sessionStorage, tokens)
  for (const key of ['document', 'history', 'location', 'MutationObserver', 'FormData', 'sessionStorage']) {
    globalThis[key] = window[key]
  }
  // Axios в форме вида спорта использует XMLHttpRequest, его тоже привязываем к тестовой БД.
  globalThis.XMLHttpRequest = class extends window.XMLHttpRequest {
    open(method, url, ...args) {
      const { pathname, search } = new URL(url, client)
      super.open(method, api + pathname + search, ...args)
    }
  }
  // Новый экземпляр сборки имитирует перезагрузку по прямому URL.
  await import(new URL('../dist' + entry + '?run=' + ++build, import.meta.url))
}

function submitLogin(username, secret = password) {
  const form = find('form')
  form.elements.username.value = username
  form.elements.password.value = secret
  form.requestSubmit()
}

async function login(username, path = '/auth') {
  await open(path)
  await waitFor(() => find('[name=username]'))
  submitLogin(username)
  await waitFor(() => find('.account strong')?.textContent === username)
}

test('Пустая БД, затем заполнение каталога и двух страниц справочника', async () => {
  await open('/events')
  await shows('Соревнований пока нет')
  await shows('API подключён')
  server.stdin.write('seed\n')
  assert.equal((await output.next()).value, 'ready')
})

test('Главная, командный формат, поиск и два фильтра, карточка, возврат к списку', async () => {
  await open('/')
  await shows('Отборочный забег')
  assert.ok(!document.body.textContent.includes('Эстафета'))
  find('a[href="/events?format=team"]').click()
  await shows('Кубок техникума')
  await shows('Спорт 11')
  const form = find('form')
  assert.equal(form.elements.format.value, 'team')
  form.elements.search.value = 'кубок'
  form.elements.sport.value = '2'
  form.requestSubmit()
  await shows('Найдено: 1')
  const filters = location.search
  const params = new URLSearchParams(filters)
  assert.deepEqual(Object.fromEntries(params), { search: 'кубок', sport: '2', format: 'team' })
  find('.event').click()
  await shows('2 : 0')
  await shows('ул. Лесная, 4')
  find('.back').click()
  await shows('Кубок техникума')
  assert.equal(location.search, filters)
  await open('/events' + filters)
  await shows('Найдено: 1')
  await shows('Спорт 11')
  assert.equal(find('[name=sport]').selectedOptions[0].textContent, 'Волейбол')
})

test('Пагинация не теряет фильтры, новый поиск сбрасывает номер страницы', async () => {
  await open('/events?search=Дистанция&format=individual&sport=1&ordering=title')
  await shows('Дистанция 09')
  assert.equal(document.querySelectorAll('.event').length, 10)
  find('.pagination button:last-child').click()
  await shows('Дистанция 11')
  assert.equal(document.querySelectorAll('.event').length, 2)
  assert.ok(location.search.includes('page=2'))
  await shows('Спорт 11')
  find('[name=search]').value = 'нет совпадений'
  find('form').requestSubmit()
  await shows('Ничего не найдено')
  assert.ok(!location.search.includes('page='))
  find('.summary a').click()
  await shows('Найдено: 16')
})

test('Прямая ссылка, личный протокол, HTTP 404 и неизвестный маршрут', async () => {
  await open('/events/1')
  await shows('00:21:05')
  await shows('Стадион «Юность»')
  await open('/events/999999')
  await shows('404')
  await open('/unknown')
  await shows('404')
})

async function checkRecovery(online) {
  server.stdin.write('stop\n')
  assert.equal((await output.next()).value, 'stopped')
  try {
    await open('/events?format=team')
    await shows('Нет связи с сервером')
    await shows('API недоступен')
  } finally {
    server.stdin.write('start\n')
    assert.equal((await output.next()).value, new URL(api).port)
  }
  if (online) window.dispatchEvent(new window.Event('online'))
  await shows('Кубок техникума')
  await shows('API подключён')
  assert.equal(location.search, '?format=team')
  assert.equal(document.querySelectorAll('.event').length, 2)
}

test('Остановка Django и восстановление каталога после online', () => checkRecovery(true))
test('Восстановление каталога по таймеру без события online', () => checkRecovery(false))

test('401 при неверном пароле, вход через закрытый маршрут, история и выход', async () => {
  await open('/profile')
  await shows('Зарегистрироваться')
  assert.equal(location.pathname, '/auth')
  submitLogin('demo_anna', 'wrong')
  await shows('Неверный логин или пароль')
  submitLogin('demo_anna')
  await shows('Вход выполнен')
  await shows('Забег на 5 км')
  assert.equal(location.pathname, '/profile')
  assert.equal(find('.account small').textContent, 'Участник')
  assert.equal(find('a[href="/admin"]'), null)
  find('td button').click()
  await shows('demo_organizer')
  find('.account button').click()
  await shows('Вы вышли из аккаунта')
  assert.equal(window.sessionStorage.length, 0)
})

test('Обновление JWT, защита ролей и выход при недействительном refresh', async () => {
  await login('demo_anna')
  await shows('Мои команды')
  window.sessionStorage.setItem('start.access', 'expired')
  const before = refreshCount
  await open('/profile', true)
  await shows('Забег на 5 км')
  assert.equal(refreshCount, before + 1)
  await open('/admin', true)
  await shows('403')
  assert.equal(find('table'), null)
  await open('/organizer/editor', true)
  await shows('403')
  assert.equal(find('form'), null)
  window.sessionStorage.setItem('start.access', 'expired')
  window.sessionStorage.setItem('start.refresh', 'expired')
  await open('/profile', true)
  await shows('Сеанс истёк')
  await shows('Зарегистрироваться')
  assert.equal(window.sessionStorage.length, 0)
})

test('Регистрация участника, автоматический вход и пустой кабинет', async () => {
  await open('/auth?mode=register')
  await shows('Создать аккаунт участника')
  submitLogin('new_runner')
  await shows('Вы пока не подавали заявок')
  assert.equal(find('.account strong').textContent, 'new_runner')
  assert.equal(location.pathname, '/profile')
})

test('Организатор, возврат в редактор, проверка дат и сохранение черновика', async () => {
  await login('demo_organizer', '/organizer/editor')
  await shows('Спорт 11')
  assert.equal(location.pathname, '/organizer/editor')
  const form = find('form')
  const data = {
    title: 'Пробный старт', capacity: 8, sport_id: 1, venue_id: 1,
    deadline: '2030-07-02T10:00', starts_at: '2030-07-02T09:00',
  }
  for (const [key, value] of Object.entries(data)) form.elements[key].value = value
  form.requestSubmit()
  await shows('Приём заявок должен закончиться до старта')
  form.elements.deadline.value = '2030-07-01T10:00'
  form.requestSubmit()
  await shows('Черновик сохранён')
  await shows('Пробный старт')
  await shows('09:00 мск')
  const path = location.pathname
  find('.back').click()
  await shows('Пробный старт')
  await open(path)
  await shows('404')
})

test('Администратор видит статистику, пользователей и справочники', async () => {
  await login('demo_admin')
  await shows('demo_organizer')
  await shows('ул. Лесная, 4')
  await shows('Спорт 11')
  assert.equal(location.pathname, '/admin')
  assert.equal(find('.account small').textContent, 'Администратор')
  assert.ok(Number(find('.totals dd').textContent) >= 6)
})

function fill(form, values) {
  for (const [name, value] of Object.entries(values)) form.elements.namedItem(name).value = value
  form.requestSubmit()
}

async function click(label, parent = document) {
  const button = () => [...parent.querySelectorAll('button,a')].find(el => el.textContent.trim() === label)
  await waitFor(() => button() && !button().disabled, 'Нет кнопки «' + label + '»')
  button().click()
}

function rowWith(text) {
  return [...document.querySelectorAll('tbody tr')].find(row => row.textContent.includes(text))
}

async function direct(path, method = 'GET', body) {
  const headers = { 'Content-Type': 'application/json' }
  const access = window.sessionStorage.getItem('start.access')
  if (access) headers.Authorization = 'Bearer ' + access
  return http(api + '/api/' + path, { method, headers, body: JSON.stringify(body) })
}

async function eventPath(title) {
  const response = await http(api + '/api/events/?search=' + encodeURIComponent(title))
  const data = await response.json()
  assert.equal(data.count, 1)
  return '/events/' + data.results[0].id
}

test('Демонстрационные старты загружаются дважды без дублей', async () => {
  for (let i = 0; i < 2; i++) {
    server.stdin.write('workflow\n')
    assert.equal((await output.next()).value, 'ready')
  }
  await open(await eventPath('Весенний кросс'))
  await shows('Войти для участия')
  await eventPath('Финал лиги')
})

test('Площадка: пустой ввод, добавление, редактирование, отмена и удаление', async () => {
  await login('demo_admin')
  await click('+ Новая площадка')
  const form = find('.venues form')
  fill(form, { name: '   ', address: 'Мира, 2' })
  await shows('Введите название площадки')
  fill(form, { name: 'Бассейн' })
  await waitFor(() => rowWith('Бассейн'))
  await click('Изменить', rowWith('Бассейн'))
  await waitFor(() => find('.venues form'))
  fill(find('.venues form'), { address: 'Полевая, 7' })
  await shows('Полевая, 7')
  window.confirm = () => false
  await click('Удалить', rowWith('Бассейн'))
  await open('/admin', true)
  await shows('Полевая, 7')
  await click('Удалить', rowWith('Бассейн'))
  await shows('Запись удалена')
  await shows('ул. Лесная, 4')
  assert.ok(!rowWith('Бассейн'))
})

test('Конфликт площадок сохраняет ввод, связанную площадку удалить нельзя', async () => {
  await login('demo_admin')
  await shows('ул. Мира, 1')
  await click('Удалить', rowWith('ул. Мира, 1'))
  await shows('Запись используется')
  await click('+ Новая площадка')
  await waitFor(() => find('.venues form'))
  const form = find('.venues form')
  fill(form, { name: 'Стадион «Юность»', address: 'ул. Мира, 1' })
  await waitFor(() => form.querySelector('[role=alert]'))
  assert.equal(form.elements.address.value, 'ул. Мира, 1')
  await click('Отмена', form)
  await waitFor(() => !find('.venues form'))
})

test('Редактирование и удаление черновика после подтверждения', async () => {
  await login('demo_organizer')
  const mine = await (await direct('events/?mine=true&search=Эстафета')).json()
  const path = '/events/' + mine.results[0].id
  await open(path, true)
  await click('Изменить')
  await waitFor(() => find('input[name=capacity]'))
  assert.equal(find('[name=format]').value, 'team')
  fill(find('form'), { capacity: 12, title: 'Новая эстафета' })
  await shows('Новая эстафета')
  await shows('0 из 12')
  window.confirm = () => false
  await click('Удалить')
  await open(path, true)
  await shows('Новая эстафета')
  await click('Удалить')
  await shows('Запись удалена')
  await open(path, true)
  await shows('404')
})

test('Сервер отклоняет удалённую площадку при создании старта, значения сохраняются', async () => {
  await login('demo_admin')
  const venue = await (await direct('venues/', 'POST', { name: 'Временная', address: 'Центр' })).json()
  await open('/organizer/editor', true)
  await shows('Временная')
  assert.equal((await direct('venues/' + venue.id + '/', 'DELETE')).status, 204)
  const form = find('.editor form')
  fill(form, { title: 'Спринт', sport_id: 1, venue_id: venue.id, capacity: 5,
    deadline: '2031-02-01T10:00', starts_at: '2031-02-02T10:00' })
  await waitFor(() => form.elements.venue_id.parentNode.querySelector('[role=alert]'))
  assert.equal(form.elements.title.value, 'Спринт')
  assert.equal(form.elements.capacity.value, '5')
})

test('Публикация черновика открывает его гостю и блокирует редактор', async () => {
  await login('demo_organizer', '/organizer/editor')
  await shows('Спорт 11')
  fill(find('form'), { title: 'Забег для всех', sport_id: 1, venue_id: 1, capacity: 3,
    deadline: '2031-02-01T10:00', starts_at: '2031-02-02T10:00' })
  await click('Опубликовать')
  await shows('Заявки и протокол')
  assert.equal(find('.danger'), null)
  const path = location.pathname
  await open('/organizer/editor?id=' + path.split('/').pop(), true)
  await shows('409')
  await open(path)
  await shows('Забег для всех')
})

test('Заявка → решение организатора → повторный вход участника и история', async () => {
  const path = await eventPath('Весенний кросс')
  await login('demo_anna')
  await open(path, true)
  await shows('Подать заявку')
  const form = find('.participation form')
  form.requestSubmit()
  form.requestSubmit()
  await shows('На рассмотрении')
  assert.equal(find('.participation'), null)
  assert.equal((await direct(path.slice(1) + '/entries/', 'POST', {})).status, 409)
  await login('demo_organizer', path + '/manage')
  await shows('demo_anna')
  await click('Открыть', rowWith('demo_anna'))
  await click('Одобрить')
  await shows('Допущено 1 из 2')
  await shows('На рассмотрении → Одобрена')
  assert.equal(find('.panel button'), null)
  await login('demo_anna')
  await waitFor(() => rowWith('Весенний кросс'))
  assert.ok(rowWith('Весенний кросс').textContent.includes('Одобрена'))
  await open(path, true)
  await shows('На рассмотрении → Одобрена')
  assert.equal(document.querySelectorAll('tbody tr').length, 2)
})

test('Отказ без причины блокируется, причина видна после повторного входа', async () => {
  const path = await eventPath('Весенний кросс')
  await login('demo_oleg')
  await open(path, true)
  await click('Подать заявку')
  await shows('На рассмотрении')
  await login('demo_admin', path + '/manage')
  await shows('demo_oleg')
  await click('Открыть', rowWith('demo_oleg'))
  await click('Отклонить')
  await waitFor(() => find('[name=reason]'))
  fill(find('.panel form'), { reason: '   ' })
  await shows('Укажите причину отказа')
  fill(find('.panel form'), { reason: 'Отсутствует справка' })
  await shows('На рассмотрении → Отклонена')
  await login('demo_oleg')
  await open(path, true)
  await shows('Отсутствует справка')
  assert.equal(find('.participation'), null)
})

test('Чужому участнику запрещены отзыв, решение и история даже по прямому URL', async () => {
  await login('demo_ilya')
  const mine = await (await direct('entries/')).json()
  const pending = mine.results.find(e => e.status === 'pending')
  await login('demo_maria')
  const path = 'entries/' + pending.id + '/'
  for (const choice of ['withdraw', 'approve', 'reject']) {
    assert.equal((await direct(path + choice + '/', 'POST', {})).status, 403)
  }
  assert.equal((await direct(path + 'history/')).status, 403)
  await open('/events/' + pending.event_id + '/manage', true)
  await shows('403')
  assert.equal(find('.queue'), null)
})

test('Создание команды, командная заявка, отзыв и запрет повтора', async () => {
  const path = await eventPath('Турнир первокурсников')
  await login('demo_maria')
  await open(path, true)
  await click('+ Создать команду')
  await waitFor(() => find('input[name=name]'))
  fill(find('.participation form'), { name: 'Ракета' })
  await waitFor(() => find('[name=team_id]')?.selectedOptions[0]?.textContent === 'Ракета')
  await click('Подать заявку')
  await shows('Моя заявка · Ракета')
  await click('Отозвать заявку')
  await shows('На рассмотрении → Отозвана')
  await open(path, true)
  await shows('Отозвана')
  assert.equal(find('.participation'), null)
})

test('Последнее место занимает только одобренная заявка', async () => {
  const path = await eventPath('Отборочный забег')
  await login('demo_organizer', path + '/manage')
  await shows('demo_ilya')
  await click('Открыть', rowWith('demo_ilya'))
  await click('Одобрить')
  await shows('Свободно 0')
  await open(path)
  await shows('Мест нет')
})

test('Личный протокол: неполные данные, занятое место, исправление, публикация', async () => {
  const path = await eventPath('Финал на 800')
  await login('demo_organizer', path + '/manage')
  await click('Опубликовать протокол')
  await shows('Заполните результаты всех')
  const results = () => document.querySelectorAll('.protocol form')
  results()[1].elements.performance.value = '02:18'
  fill(results()[0], { place: 1, performance: '02:05' })
  await waitFor(() => results()[0]?.elements.place.defaultValue === '1')
  assert.equal(results()[1].elements.performance.value, '02:18')
  fill(results()[1], { place: 1 })
  await shows('Это место уже занято')
  fill(results()[1], { place: 2 })
  await waitFor(() => results()[1]?.elements.place.defaultValue === '2')
  await click('Опубликовать протокол')
  await shows('Протокол опубликован')
  await open(path)
  await shows('02:18')
  assert.ok(find('tbody tr').textContent.includes('02:05'))
})

test('Командный протокол: две разные команды, счёт, изменение и публикация', async () => {
  const path = await eventPath('Финал лиги')
  await login('demo_organizer', path + '/manage')
  await shows('Добавить матч')
  const form = find('.protocol form')
  const teams = form.elements.home_entry_id.options
  fill(form, { home_entry_id: teams[1].value, away_entry_id: teams[1].value, home_score: 2, away_score: 0 })
  await shows('Выберите другую команду')
  fill(form, { away_entry_id: teams[2].value })
  await shows('2 : 0')
  await click('Изменить', find('.protocol'))
  await shows('Сохранить счёт')
  fill(find('.protocol form'), { away_score: 1 })
  await shows('2 : 1')
  await click('Опубликовать протокол')
  await shows('Протокол опубликован')
  await open(path)
  await shows('2 : 1')
  assert.equal(find('form'), null)
})

test('Билет, ручная отметка и подтверждение в кабинете', async () => {
  const path = await eventPath('Весенний кросс')
  await login('demo_anna')
  await waitFor(() => rowWith('Весенний кросс'))
  await click('QR-билет', rowWith('Весенний кросс'))
  await waitFor(() => find('.ticket-code svg'))
  assert.ok(find('.ticket').textContent.includes('demo_anna'))
  await login('demo_organizer', path + '/manage')
  await shows('На месте 0 из 1')
  await click('Отметить', rowWith('demo_anna'))
  await shows('На месте 1 из 1')
  await login('demo_anna')
  await open(path, true)
  await shows('Присутствие отмечено')
  assert.equal(find('.ticket-code'), null)
})

test('Жеребьёвка, полуфиналы, финал и общедоступный результат', async () => {
  const path = await eventPath('Кубок четырёх команд')
  await login('demo_organizer', path + '/manage')
  await click('Провести жеребьёвку')
  await shows('Полуфиналы')
  assert.equal(document.querySelectorAll('.round').length, 2)
  for (let i = 0; i < 3; i++) {
    await click('Внести счёт')
    await waitFor(() => find('.game form'))
    fill(find('.game form'), { home_score: 2, away_score: 1 })
    await waitFor(() => document.querySelectorAll('.game .won').length === i + 1)
  }
  await shows('Победитель')
  const champion = find('.champion').textContent
  await click('Опубликовать протокол')
  await shows('Протокол опубликован')
  await open(path)
  await shows(champion)
  assert.equal(find('.bracket button'), null)
})

test('Отчёт по датам и защита маршрута аналитики', async () => {
  await login('demo_anna', '/analytics')
  await shows('403')
  await login('demo_admin', '/analytics')
  await shows('Заполненность стартов')
  assert.ok(find('.ring') && find('.timeline'))
  fill(find('.analytics form'), { start: '2040-01-01' })
  await shows('За этот период нет')
  await click('За всё время')
  await shows('Заполненность стартов')
})

test('Локальные подсказки, сохранение точки и переход из карточки на карту', async () => {
  await login('demo_admin')
  await click('+ Новая площадка')
  const form = find('.venues form')
  form.elements.address.value = 'Мира'
  form.elements.address.dispatchEvent(new window.Event('input', { bubbles: true }))
  await waitFor(() => find('[role=option]'))
  find('[role=option]').click()
  await shows('Координаты')
  assert.equal(form.elements.address.value, 'ул. Мира, 1')
  fill(form, { name: 'Площадка с меткой' })
  await waitFor(() => rowWith('Площадка с меткой'))
  const venue = (await (await direct('venues/?search=' + encodeURIComponent('с меткой'))).json()).results[0]
  assert.equal(venue.latitude, 55.9520923)
  assert.equal(venue.longitude, 37.3273799)
  await open(await eventPath('Весенний кросс'))
  await click('Показать на карте')
  await shows('Построить маршрут')
  assert.match(find('.location-info a').href, /55.9520923,37.3273799/)
})

test('Администратор добавляет вид спорта и назначает организатора через интерфейс', async () => {
  await login('demo_admin')
  await click('Добавить вид спорта')
  await waitFor(() => find('form input[name=name]'))
  const input = find('form input[name=name]')
  Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set.call(input, 'Теннис')
  input.dispatchEvent(new window.Event('input', { bubbles: true }))
  input.form.requestSubmit()
  await waitFor(() => rowWith('Теннис'))
  await click('Назначить организатором', rowWith('new_runner'))
  await shows('Роль изменена')
  await login('new_runner', '/organizer/editor')
  await shows('Теннис')
  assert.equal(find('.account small').textContent, 'Организатор')
})

test('DRF возвращает 403, если администратор отозвал роль в открытом сеансе', async () => {
  await login('demo_organizer')
  await waitFor(() => find('.pagination button:last-child'))
  const headers = { 'Content-Type': 'application/json' }
  const response = await http(api + '/api/auth/login/', {
    method: 'POST', headers, body: JSON.stringify({ username: 'demo_admin', password }),
  })
  headers.Authorization = 'Bearer ' + (await response.json()).access
  const users = await (await http(api + '/api/users/?search=demo_organizer', { headers })).json()
  const change = await http(api + '/api/users/' + users.results[0].id + '/role/', {
    method: 'POST', headers, body: JSON.stringify({ role: 'participant' }),
  })
  assert.equal(change.status, 200)
  find('.pagination button:last-child').click()
  await shows('403')
  await shows('Недостаточно прав для этой операции')
  assert.equal(find('.event'), null)
})
