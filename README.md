# Форма

**Тема** — информационная система для записи в спортивные секции. Участник выбирает тренировочную группу и подаёт заявку. Тренер принимает решение по заявкам в свои группы. Администратор ведёт каталог, расписание и роли.

## Состояние проекта

Выполнены технические этапы № 12–16. В React участник подаёт и отменяет заявку, тренер подтверждает или отклоняет её, администратор управляет секциями, группами и расписанием. На сервере работают семь предметных моделей, Django Admin и 24 адреса REST API. Тема ожидает согласования с преподавателем.

| Материал | Содержание |
| --- | --- |
| [4.1. Техническое задание](docs/4.1-specification.md) | 10 требований, роли, бизнес-процессы, сценарии и переходы статусов |
| [4.2. База данных](docs/4.2-database.md) | ER-диаграмма из семи предметных моделей, ключи и ограничения |
| [4.3. Архитектура и интерфейс](docs/4.3-architecture.md) | Схема компонентов, карта восьми экранов и три черновых макета |
| [4.4. Модели и бизнес-правила](docs/4.4-models.md) | Миграции, ограничения, сохранение статусов и структура сериализаторов |
| [4.5. REST API и разграничение доступа](docs/4.5-api.md) | JWT, изоляция заявок, правила записи, статистика и HTTP-проверки |
| [4.6. Django Admin](docs/4.6-admin.md) | Настройка списков, скриншот, демоданные и проверки форм |
| [4.7. Страницы React](docs/4.7-frontend.md) | Маршруты, сессия, реальные данные и мобильные скриншоты |
| [Контракт REST API](docs/api.md) | 24 адреса API с методами, матрицей доступа, примерами и ошибками |
| [Приёмка задания № 16](docs/checks/workflow-16.md) | Сквозные проверки, демонстрационный сценарий и скриншоты |

Диаграммы отображаются в Markdown-просмотрщике с поддержкой Mermaid. Серверный код находится в `backend/server`, клиентский — в `frontend/src`. SQLite хранит данные в `backend/server/sections.sqlite3`.

## Локальный запуск в Windows PowerShell

Понадобятся Python 3.13 или 3.14 и Node.js 24. Команды выполняются из корня репозитория.

~~~powershell
if (-not (Test-Path backend/.venv/Scripts/python.exe)) {
    python -m venv backend/.venv
}
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt

if (-not (Test-Path backend/.env)) {
    backend/.venv/Scripts/python.exe -c "from pathlib import Path; import secrets; template = Path('backend/.env.example').read_text(encoding='utf-8'); Path('backend/.env').write_text(template.replace('DJANGO_SECRET_KEY=', 'DJANGO_SECRET_KEY=' + secrets.token_urlsafe(50)), encoding='utf-8')"
}

backend/.venv/Scripts/python.exe backend/server/manage.py migrate
backend/.venv/Scripts/python.exe backend/server/manage.py check
npm.cmd --prefix frontend ci
~~~

В первом терминале запустите Django.

~~~powershell
backend/.venv/Scripts/python.exe backend/server/manage.py runserver 127.0.0.1:8000
~~~

Во втором запустите Vite.

~~~powershell
npm.cmd --prefix frontend run dev
~~~

Откройте [React](http://127.0.0.1:5173/). Индикатор внизу страницы должен показать «API подключён». [Серверный endpoint](http://127.0.0.1:8000/api/health/) возвращает `{"status":"ok"}`.

Для другого адреса API скопируйте `frontend/.env.example` в `frontend/.env` и измените `VITE_API_URL`. Origin клиента указывается в `CORS_ALLOWED_ORIGINS` в `backend/.env`. Параметры `VITE_*` попадают в клиентскую сборку. Локальные `.env` и база исключены из Git.

## Запуск в Docker

Создайте `backend/.env` с непустым `DJANGO_SECRET_KEY` командой из инструкции выше. SQLite в Compose хранится в томе `sections-data`. Миграции применяются при запуске backend.

~~~powershell
docker compose up --build -d
~~~

[React](http://localhost/), [health-check](http://localhost/api/health/) и [Django Admin](http://localhost/admin/) доступны на порту 80. Панель управления React открывается по адресу `/management` после входа администратора.

## Демонстрационные данные

После миграций выполните команду наполнения.

~~~powershell
backend/.venv/Scripts/python.exe backend/server/manage.py seed
~~~

Для запущенного Compose используйте `docker compose exec backend python server/manage.py seed`. Команда также создаст три группы доступа Django и семь демонстрационных аккаунтов.

| Роль | Учётные записи | Переменная для пароля при первом создании |
| --- | --- | --- |
| Администратор | `forma_demo_admin` | `SEED_ADMIN_PASSWORD` |
| Тренер | `forma_demo_elena`, `forma_demo_ilya` | `SEED_COACH_PASSWORD` |
| Участник | `forma_demo_anna`, `forma_demo_maksim`, `forma_demo_daria`, `forma_demo_oleg` | `SEED_PARTICIPANT_PASSWORD` |

Если переменные пусты, команда выводит сгенерированные пароли новых аккаунтов. Повторный запуск сохраняет данные и пароли. Откройте [локальную Django Admin](http://127.0.0.1:8000/admin/) как `forma_demo_admin`. Пример наполненной базы показан в [JSON-снимке](docs/checks/seed-13.json).

Для демонстрации задания № 16 выполните `seed_workflow`. Команда включает обычное наполнение и добавляет секцию «Плавание · демонстрационный набор» с одним местом и ожидающей заявкой Максима.

~~~powershell
backend/.venv/Scripts/python.exe backend/server/manage.py seed_workflow
~~~

Откройте адрес секции из вывода команды. Войдите как `forma_demo_anna` и подайте заявку в стартовую группу. Затем зайдите как `forma_demo_elena`, откройте заявку Анны в очереди и подтвердите её. Вернитесь в кабинет Анны и откройте историю заявки. Для проверки в двух вкладках используйте кнопку обновления списка или заявки. Повторный запуск `seed_workflow` сохраняет принятые решения.

## Проверка REST API

[Публичный каталог](http://127.0.0.1:8000/api/sections/?ordering=name) возвращает первую страницу секций. Для входа отправьте логин и пароль одной из демонстрационных ролей в `POST /api/auth/login/`, затем передайте access-токен в заголовке `Authorization: Bearer <access>`. При необходимости для токенов можно задать отдельный `JWT_SIGNING_KEY` в `backend/.env`.

[Протокол HTTP-проверок](docs/checks/http-14.md) показывает регистрацию и обновление JWT, работу каталога и обработку заявки.

## Проверка страниц React

После наполнения базы откройте [каталог](http://127.0.0.1:5173/sections). Найдите школу плавания по названию, выберите вид спорта и уровень подготовки. Откройте карточку и раскройте расписание группы. При возврате в каталог фильтры сохраняются в адресе.

Войдите на [странице авторизации](http://127.0.0.1:5173/auth) под одной из демонстрационных ролей. В кабинете участника доступны заявки и история решений, в очереди тренера — подтверждение и отказ. Во вкладках «Секции» и «Группы» администратор может создавать, редактировать и удалять записи. Расписание сохраняется отдельной формой в редакторе группы. [Протокол проверки React](docs/checks/frontend-15.md) содержит сценарии задания № 15.

## Проверки

~~~powershell
backend/.venv/Scripts/python.exe backend/server/manage.py makemigrations --check --dry-run
backend/.venv/Scripts/python.exe backend/server/manage.py test accounts sections enrollments server
npm.cmd --prefix frontend run build
~~~

Сохранённый вывод проверок находится в [протоколе тестов](docs/checks/tests-14.txt).

## Контрольный план на 8–14 декабря 2026 года

| Дата | Результат |
| --- | --- |
| 8 декабря | Задание № 13. Модели, ограничения, миграции, Django Admin, тестовые данные и проверки моделей |
| 9 декабря | Задание № 14. DRF API, JWT, права по ролям и объектам, API-тесты |
| 10 декабря | Задание № 15. Подключение React к API, каталог, карточка, кабинет и адаптация |
| 11 декабря | Задание № 16. Две CRUD-формы и сквозной сценарий записи и рассмотрения заявки |
| 12 декабря | Задание № 17. Сквозная проверка, исправления и материалы тестирования |
| 13 декабря | Контрольный запуск по README, сверка записки и репетиция |
| 14 декабря | Задание № 18. Контрольная сборка, приёмка и защита |
