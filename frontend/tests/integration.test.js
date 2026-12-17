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
  Object.assign(window.sessionStorage, tokens)
  for (const key of ['document', 'history', 'location', 'MutationObserver', 'FormData']) {
    globalThis[key] = window[key]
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
