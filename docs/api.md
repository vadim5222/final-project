# Контракт REST API

Префикс маршрутов — `/api`. В каркасе задания № 12 работает только `GET /api/health/`. Остальные строки описывают контракт для реализации в задании № 14.

Все тела запросов и ответов передаются в JSON. В закрытые маршруты клиент передаёт заголовок `Authorization: Bearer <access>`. Идентификаторы целочисленные. Списки используют поля `count`, `next`, `previous` и `results` и принимают `page`. Успешный `DELETE` возвращает 204 без тела.

| Метод и путь | Доступ | Пример запроса | Успех | Ошибки |
| --- | --- | --- | --- | --- |
| `GET /health/` | Все | Без тела | 200 `{"status":"ok"}` | 405 для другого метода |
| `POST /auth/register/` | Гость | `{"username":"anna","password":"<пароль>"}` | 201 `{"id":12,"username":"anna","role":"participant"}` | 400 `validation_error` |
| `POST /auth/login/` | Все | `{"username":"anna","password":"<пароль>"}` | 200 `{"access":"<токен>","refresh":"<токен>"}` | 400 `validation_error`, 401 `invalid_credentials` |
| `POST /auth/refresh/` | С действующим refresh | `{"refresh":"<токен>"}` | 200 `{"access":"<токен>"}` | 400 `validation_error`, 401 `token_invalid` |
| `GET /auth/me/` | Авторизованные | Без тела | 200 `{"id":12,"username":"anna","role":"participant"}` | 401 |
| `GET, POST /sports/` | GET все, POST администратор | GET `?page=1`, POST `{"name":"Плавание"}` | 200 список, 201 `{"id":1,"name":"Плавание"}` | 400, 401, 403 |
| `PATCH, DELETE /sports/{id}/` | Администратор | PATCH `{"name":"Спортивное плавание"}`, DELETE без тела | 200 изменённый вид спорта, 204 | 400, 401, 403, 404, 409 `protected_reference` |
| `GET, POST /venues/` | GET все, POST администратор | GET `?page=1`, POST `{"name":"Волна","address":"ул. Мира, 10"}` | 200 список, 201 `{"id":2,"name":"Волна","address":"ул. Мира, 10"}` | 400, 401, 403 |
| `PATCH, DELETE /venues/{id}/` | Администратор | PATCH `{"address":"ул. Мира, 12"}`, DELETE без тела | 200 изменённая площадка, 204 | 400, 401, 403, 404, 409 `protected_reference` |
| `GET, POST /sections/` | GET все, POST администратор | GET `?search=Плавание&sport=1&level=beginner&ordering=name`, POST тело секции | 200 список, 201 секция | 400, 401, 403 |
| `GET, PATCH, DELETE /sections/{id}/` | GET все для опубликованных, администратор также для черновиков. Запись — администратор | PATCH `{"is_published":true}`, GET и DELETE без тела | 200 секция, 204 | 400, 401, 403, 404, 409 `protected_reference` |
| `GET, POST /groups/` | GET все для опубликованных секций, администратор также для черновиков. POST — администратор | GET `?section=3&level=beginner`, POST тело группы | 200 список, 201 группа | 400, 401, 403 |
| `GET, PATCH, DELETE /groups/{id}/` | GET все для опубликованных секций, администратор также для черновиков. Запись — администратор | PATCH `{"capacity":14}`, GET и DELETE без тела | 200 группа, 204 | 400, 401, 403, 404, 409 `protected_reference` или `capacity_below_confirmed` |
| `GET, PUT /groups/{id}/schedule/` | GET все для опубликованных секций, администратор также для черновиков. PUT — администратор | PUT `{"slots":[{"weekday":2,"starts_at":"18:00","ends_at":"19:00"}]}` | 200 `{"slots":[{"id":4,"weekday":2,"starts_at":"18:00","ends_at":"19:00"}]}` | 400, 401, 403, 404 |
| **`POST /groups/{id}/apply/`** | Участник | `{}` | 201 заявка со статусом `pending` | 400, 401, 403, 404, 409 `enrollment_exists`, `intake_closed` или `group_full` |
| `GET /enrollments/` | Участник, только свои заявки | `?page=1` | 200 список заявок | 401, 403 |
| `GET /enrollments/{id}/` | Владелец или тренер группы | Без тела | 200 заявка | 401, 403, 404 |
| `GET /enrollments/{id}/history/` | Владелец или тренер группы | Без тела | 200 список переходов | 401, 403, 404 |
| `POST /enrollments/{id}/cancel/` | Владелец заявки | `{}` | 200 заявка со статусом `cancelled` | 400, 401, 403, 404, 409 `invalid_transition` или `season_started` |
| `GET /coach/enrollments/` | Тренер, только его группы | `?group=5&status=pending` | 200 список заявок | 400, 401, 403 |
| `POST /enrollments/{id}/decision/` | Тренер назначенной группы | `{"action":"reject","reason":"Уровень группы не подходит"}` или `{"action":"approve"}` | 200 заявка со статусом `rejected` либо `approved` | 400, 401, 403, 404, 409 `invalid_transition`, `season_started` или `group_full` |
| `GET /users/` | Администратор | `?page=1` | 200 список из объектов вида `{"id":8,"username":"elena","role":"coach"}` | 401, 403 |
| `PATCH /users/{id}/role/` | Администратор | `{"role":"coach"}` | 200 `{"id":8,"username":"elena","role":"coach"}` | 400, 401, 403, 404, 409 `coach_assigned` при снятии роли у назначенного тренера |

Каталог включает только опубликованные секции для гостей, участников и тренеров. Администратор может добавить `visibility=all` к спискам секций и групп. Комбинированные фильтры каталога применяются одновременно. Допустимые значения уровня — `beginner`, `intermediate`, `advanced`.

## Примеры основных ресурсов

**Секция.** Для создания секции отправьте это тело в `POST /api/sections/`.

~~~json
{"sport":1,"name":"Плавание","description":"Тренировки в бассейне","is_published":true}
~~~

Сервер возвращает объект с кодом `201 Created` при создании или `200 OK` при чтении.

~~~json
{
  "id": 3,
  "sport": {"id": 1, "name": "Плавание"},
  "name": "Плавание",
  "description": "Тренировки в бассейне",
  "is_published": true
}
~~~

**Группа.** Для создания группы отправьте это тело в `POST /api/groups/`.

~~~json
{
  "section": 3,
  "venue": 2,
  "coach": 8,
  "name": "Начинающие",
  "level": "beginner",
  "capacity": 12,
  "starts_on": "2027-09-01",
  "ends_on": "2027-11-30",
  "enrollment_deadline": "2027-08-25T18:00:00+03:00",
  "is_open": true
}
~~~

При чтении `section`, `venue` и `coach` возвращаются как объекты с идентификатором и отображаемым именем. Ответ также включает адрес площадки и число свободных мест.

~~~json
{
  "id": 5,
  "section": {"id": 3, "name": "Плавание"},
  "venue": {"id": 2, "name": "Волна", "address": "ул. Мира, 10"},
  "coach": {"id": 8, "username": "elena"},
  "name": "Начинающие",
  "level": "beginner",
  "capacity": 12,
  "spots_available": 12,
  "starts_on": "2027-09-01",
  "ends_on": "2027-11-30",
  "enrollment_deadline": "2027-08-25T18:00:00+03:00",
  "is_open": true
}
~~~

**Заявка.** Участник отправляет `POST /api/groups/5/apply/` с телом `{}`. Сервер берёт участника из токена и сам устанавливает статус. Сервер возвращает созданную заявку с кодом `201 Created`.

~~~json
{
  "id": 7,
  "group": {"id": 5, "name": "Начинающие", "section_name": "Плавание"},
  "participant": {"id": 12, "username": "anna"},
  "status": "pending",
  "created_at": "2027-08-20T12:15:00+03:00"
}
~~~

После подтверждения вернётся тот же объект со статусом `approved`. Ответ на `GET /api/enrollments/7/history/` содержит два перехода.

~~~json
{
  "count": 2,
  "next": null,
  "previous": null,
  "results": [
    {"from_status": null, "to_status": "pending", "actor": 12, "reason": "", "created_at": "2027-08-20T12:15:00+03:00"},
    {"from_status": "pending", "to_status": "approved", "actor": 8, "reason": "", "created_at": "2027-08-21T11:00:00+03:00"}
  ]
}
~~~

## Ошибки и ограничения операции

| HTTP | Формат и смысл |
| --- | --- |
| 400 | `{"code":"validation_error","detail":"Проверьте поля","fields":{"reason":["Укажите причину отказа"]}}` |
| 401 | `{"code":"authentication_required","detail":"Войдите в систему"}`. Для ошибок входа и токенов используются коды из таблицы маршрутов |
| 403 | `{"code":"permission_denied","detail":"У вашей роли нет доступа"}` |
| 404 | `{"code":"not_found","detail":"Объект не найден"}`, в том числе при обращении к чужой заявке или неопубликованной секции без соответствующего доступа |
| 409 | `{"code":"group_full","detail":"В группе больше нет свободных мест"}`. Конкретный код зависит от конфликта |

Поля `participant` и `status` во входных данных заявки отклоняются. Отказ тренера требует непустого `reason`. С подтверждением занятого последнего места одна транзакция завершается успешно, а следующая получает `409 group_full`. Вторая заявка сохраняет статус `pending`. `PUT` расписания заменяет весь список слотов группы одной операцией.
