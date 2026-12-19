# Задание № 14. Проверка REST API по HTTP

Три сценария выполнены через настоящий HTTP-сервер Django на отдельной SQLite после migrate и seed. Передача JWT шла в заголовке `Authorization: Bearer <access>`. Пароли и токены заменены маркерами.

## 1. Регистрация, JWT и профиль

| Клиент | Запрос | Тело | HTTP | Ответ |
| --- | --- | --- | ---: | --- |
| Гость | `POST /api/auth/register/` | `{"username":"forma_http_anna","password":"<скрыто>"}` | 201 | `{"id":8,"username":"forma_http_anna","role":"participant"}` |
| Участник | `POST /api/auth/login/` | `{"username":"forma_http_anna","password":"<скрыто>"}` | 200 | `{"refresh":"<скрыто>","access":"<скрыто>"}` |
| Гость | `GET /api/auth/me/` | — | 401 | `{"code":"authentication_required","detail":"Войдите в систему."}` |
| Участник | `GET /api/auth/me/` | — | 200 | `{"id":8,"username":"forma_http_anna","role":"participant"}` |
| Гость | `POST /api/auth/refresh/` | `{"refresh":"<скрыто>"}` | 200 | `{"access":"<скрыто>"}` |
| Участник | `GET /api/auth/me/` | — | 200 | `{"id":8,"username":"forma_http_anna","role":"participant"}` |

## 2. Фильтры каталога и управление секцией

| Клиент | Запрос | Тело | HTTP | Ответ |
| --- | --- | --- | ---: | --- |
| Гость | `GET /api/sports/` | — | 200 | `[{"id":2,"name":"Волейбол"},{"id":3,"name":"ОФП"},{"id":1,"name":"Плавание"},{"id":4,"name":"Теннис"}]` |
| Гость | `GET /api/sections/?search=ШКОЛА&sport=1&level=intermediate&ordering=starts_on` | — | 200 | `{"count":1,"next":null,"previous":null,"results":[{"id":1,"sport":{"id":1,"name":"Плавание"},"name":"Школа плавания","description":"Техника плавания и дыхания в бассейне.","is_published":true}]}` |
| Гость | `GET /api/groups/?section=1&level=intermediate` | — | 200 | `[{"id":2,"section":{"id":1,"name":"Школа плавания"},"venue":{"id":1,"name":"Бассейн «Волна»","address":"ул. Мира, 10"},"coach":{"id":2,"username":"forma_demo_elena"},"name":"Утренняя","level":"intermediate","capacity":1,"spots_available":1,"starts_on":"2027-01-30","ends_on":"2027-04-30","enrollment_deadline":"2027-01-16T20:00:00+03:00","is_open":true}]` |
| Гость | `GET /api/groups/2/schedule/` | — | 200 | `{"slots":[{"id":3,"weekday":1,"starts_at":"09:00","ends_at":"10:00"},{"id":4,"weekday":6,"starts_at":"09:00","ends_at":"10:00"}]}` |
| Администратор | `POST /api/auth/login/` | `{"username":"forma_demo_admin","password":"<скрыто>"}` | 200 | `{"refresh":"<скрыто>","access":"<скрыто>"}` |
| Администратор | `POST /api/sections/` | `{"sport":1,"name":"Пробная секция","is_published":false}` | 201 | `{"id":7,"sport":{"id":1,"name":"Плавание"},"name":"Пробная секция","description":"","is_published":false}` |
| Гость | `GET /api/sections/7/` | — | 404 | `{"code":"not_found","detail":"Объект не найден."}` |
| Администратор | `GET /api/sections/7/` | — | 200 | `{"id":7,"sport":{"id":1,"name":"Плавание"},"name":"Пробная секция","description":"","is_published":false}` |
| Администратор | `PATCH /api/sections/7/` | `{"name":"Проверка CRUD"}` | 200 | `{"id":7,"sport":{"id":1,"name":"Плавание"},"name":"Проверка CRUD","description":"","is_published":false}` |
| Администратор | `DELETE /api/sections/7/` | — | 204 | — |

## 3. Заявка, изоляция данных и последнее место

| Клиент | Запрос | Тело | HTTP | Ответ |
| --- | --- | --- | ---: | --- |
| Участник | `POST /api/groups/2/apply/` | `{"participant":1,"status":"approved"}` | 400 | `{"code":"validation_error","detail":"Проверьте поля.","fields":{"participant":["Поле нельзя передавать в этой операции."],"status":["Поле нельзя передавать в этой операции."]}}` |
| Участник | `POST /api/groups/2/apply/` | `{}` | 201 | `{"id":12,"group":{"id":2,"name":"Утренняя","section_name":"Школа плавания"},"participant":{"id":8,"username":"forma_http_anna"},"status":"pending","created_at":"2026-12-19T20:36:08.069936+03:00"}` |
| Участник | `POST /api/groups/2/apply/` | `{}` | 409 | `{"code":"enrollment_exists","detail":"Заявка в эту группу уже существует."}` |
| Другой участник | `POST /api/auth/login/` | `{"username":"forma_demo_oleg","password":"<скрыто>"}` | 200 | `{"refresh":"<скрыто>","access":"<скрыто>"}` |
| Другой участник | `GET /api/enrollments/12/` | — | 404 | `{"code":"not_found","detail":"Объект не найден."}` |
| Участник | `POST /api/enrollments/12/decision/` | `{"action":"approve"}` | 403 | `{"code":"permission_denied","detail":"У вашей роли нет доступа."}` |
| Тренер | `POST /api/auth/login/` | `{"username":"forma_demo_elena","password":"<скрыто>"}` | 200 | `{"refresh":"<скрыто>","access":"<скрыто>"}` |
| Тренер | `GET /api/coach/enrollments/?group=2&status=pending` | — | 200 | `[12,4,3]` |
| Тренер | `POST /api/enrollments/12/decision/` | `{"action":"approve"}` | 200 | `{"id":12,"group":{"id":2,"name":"Утренняя","section_name":"Школа плавания"},"participant":{"id":8,"username":"forma_http_anna"},"status":"approved","created_at":"2026-12-19T20:36:08.069936+03:00"}` |
| Тренер | `POST /api/enrollments/4/decision/` | `{"action":"approve"}` | 409 | `{"code":"group_full","detail":"В группе больше нет свободных мест."}` |
| Участник | `GET /api/stats/` | — | 403 | `{"code":"permission_denied","detail":"У вашей роли нет доступа."}` |
| Администратор | `GET /api/stats/` | — | 200 | `{"sports":4,"venues":4,"sections":{"total":6,"published":5},"groups":12,"enrollments":{"total":12,"pending":5,"approved":5,"rejected":1,"cancelled":1}}` |
| Участник | `POST /api/enrollments/12/cancel/` | `{}` | 200 | `{"id":12,"group":{"id":2,"name":"Утренняя","section_name":"Школа плавания"},"participant":{"id":8,"username":"forma_http_anna"},"status":"cancelled","created_at":"2026-12-19T20:36:08.069936+03:00"}` |
| Участник | `GET /api/enrollments/12/history/` | — | 200 | `[{"from_status":null,"to_status":"pending","actor":8,"reason":"","created_at":"2026-12-19T20:36:08.069936+03:00"},{"from_status":"pending","to_status":"approved","actor":2,"reason":"","created_at":"2026-12-19T20:36:08.682161+03:00"},{"from_status":"approved","to_status":"cancelled","actor":8,"reason":"","created_at":"2026-12-19T20:36:08.778295+03:00"}]` |

Успешно проверено HTTP-запросов после проверки доступности — 30.

Отдельно отправлены два одновременных запроса на запись одного участника в одну группу. Сервер вернул `201 Created` и `409 enrollment_exists`. Последующее чтение личного списка показало одну сохранённую заявку в эту группу.
