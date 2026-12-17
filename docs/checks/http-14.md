# Протокол HTTP-сценариев задания № 14

Запросы к Django через HTTP на отдельной SQLite. Пароли и JWT скрыты.

## 1. Регистрация, обновление JWT и доступ участника

### 1. GET /api/auth/me/

Пользователь — гость. HTTP **401**.

~~~http
GET /api/auth/me/ HTTP/1.1

HTTP/1.1 401 Unauthorized
{
  "code": "unauthorized",
  "detail": "Требуется вход или действующий токен."
}
~~~

### 2. POST /api/auth/register/

Пользователь — гость. HTTP **201**.

~~~http
POST /api/auth/register/ HTTP/1.1
Content-Type: application/json

{"username": "runner_http", "password": "<скрыто>"}

HTTP/1.1 201 Created
{
  "id": 7,
  "username": "runner_http",
  "role": "participant"
}
~~~

### 3. POST /api/auth/login/

Пользователь — гость. HTTP **200**.

~~~http
POST /api/auth/login/ HTTP/1.1
Content-Type: application/json

{"username": "runner_http", "password": "<скрыто>"}

HTTP/1.1 200 OK
{
  "refresh": "<скрыто>",
  "access": "<скрыто>"
}
~~~

### 4. POST /api/auth/refresh/

Пользователь — гость. HTTP **200**.

~~~http
POST /api/auth/refresh/ HTTP/1.1
Content-Type: application/json

{"refresh": "<скрыто>"}

HTTP/1.1 200 OK
{
  "access": "<скрыто>"
}
~~~

### 5. GET /api/auth/me/

Пользователь — runner_http. HTTP **200**.

~~~http
GET /api/auth/me/ HTTP/1.1
Authorization: Bearer <скрыто>

HTTP/1.1 200 OK
{
  "id": 7,
  "username": "runner_http",
  "role": "participant"
}
~~~

### 6. GET /api/stats/

Пользователь — runner_http. HTTP **403**.

~~~http
GET /api/stats/ HTTP/1.1
Authorization: Bearer <скрыто>

HTTP/1.1 403 Forbidden
{
  "code": "forbidden",
  "detail": "Недостаточно прав для этой операции."
}
~~~

## 2. Создание старта, заявка и решение организатора

### 7. POST /api/auth/login/

Пользователь — гость. HTTP **200**.

~~~http
POST /api/auth/login/ HTTP/1.1
Content-Type: application/json

{"username": "demo_admin", "password": "<скрыто>"}

HTTP/1.1 200 OK
{
  "refresh": "<скрыто>",
  "access": "<скрыто>"
}
~~~

### 8. POST /api/venues/

Пользователь — demo_admin. HTTP **201**.

~~~http
POST /api/venues/ HTTP/1.1
Authorization: Bearer <скрыто>
Content-Type: application/json

{"name": "Манеж", "address": "Мира, 2"}

HTTP/1.1 201 Created
{
  "id": 3,
  "name": "Манеж",
  "address": "Мира, 2"
}
~~~

### 9. POST /api/auth/login/

Пользователь — гость. HTTP **200**.

~~~http
POST /api/auth/login/ HTTP/1.1
Content-Type: application/json

{"username": "demo_organizer", "password": "<скрыто>"}

HTTP/1.1 200 OK
{
  "refresh": "<скрыто>",
  "access": "<скрыто>"
}
~~~

### 10. POST /api/events/

Пользователь — demo_organizer. HTTP **201**.

~~~http
POST /api/events/ HTTP/1.1
Authorization: Bearer <скрыто>
Content-Type: application/json

{"title": "Спринт", "sport_id": 1, "venue_id": 3, "format": "individual", "capacity": 1, "starts_at": "2026-12-20T22:09:24+03:00", "deadline": "2026-12-19T22:09:24+03:00"}

HTTP/1.1 201 Created
{
  "id": 7,
  "title": "Спринт",
  "organizer_id": 2,
  "organizer": {
    "id": 2,
    "username": "demo_organizer"
  },
  "sport": {
    "id": 1,
    "name": "Бег"
  },
  "venue": {
    "id": 3,
    "name": "Манеж",
    "address": "Мира, 2"
  },
  "format": "individual",
  "deadline": "2026-12-19T22:09:24+03:00",
  "starts_at": "2026-12-20T22:09:24+03:00",
  "capacity": 1,
  "available": 1,
  "status": "draft"
}
~~~

### 11. GET /api/events/7/

Пользователь — гость. HTTP **404**.

~~~http
GET /api/events/7/ HTTP/1.1

HTTP/1.1 404 Not Found
{
  "code": "not_found",
  "detail": "Объект или страница не найдены."
}
~~~

### 12. POST /api/events/7/publish/

Пользователь — demo_organizer. HTTP **200**.

~~~http
POST /api/events/7/publish/ HTTP/1.1
Authorization: Bearer <скрыто>
Content-Type: application/json

{}

HTTP/1.1 200 OK
{
  "id": 7,
  "title": "Спринт",
  "organizer_id": 2,
  "organizer": {
    "id": 2,
    "username": "demo_organizer"
  },
  "sport": {
    "id": 1,
    "name": "Бег"
  },
  "venue": {
    "id": 3,
    "name": "Манеж",
    "address": "Мира, 2"
  },
  "format": "individual",
  "deadline": "2026-12-19T22:09:24+03:00",
  "starts_at": "2026-12-20T22:09:24+03:00",
  "capacity": 1,
  "available": 1,
  "status": "published"
}
~~~

### 13. POST /api/events/7/entries/

Пользователь — runner_http. HTTP **400**.

~~~http
POST /api/events/7/entries/ HTTP/1.1
Authorization: Bearer <скрыто>
Content-Type: application/json

{"status": "approved"}

HTTP/1.1 400 Bad Request
{
  "code": "validation_error",
  "detail": "Проверьте поля.",
  "fields": {
    "status": [
      "Поле нельзя передавать в этой операции."
    ]
  }
}
~~~

### 14. POST /api/events/7/entries/

Пользователь — runner_http. HTTP **201**.

~~~http
POST /api/events/7/entries/ HTTP/1.1
Authorization: Bearer <скрыто>
Content-Type: application/json

{}

HTTP/1.1 201 Created
{
  "id": 11,
  "event_id": 7,
  "event": "Спринт",
  "applicant_id": 7,
  "applicant": "runner_http",
  "team_id": null,
  "team": null,
  "status": "pending",
  "created_at": "2026-12-17T22:09:24.767388+03:00"
}
~~~

### 15. POST /api/events/7/entries/

Пользователь — runner_http. HTTP **409**.

~~~http
POST /api/events/7/entries/ HTTP/1.1
Authorization: Bearer <скрыто>
Content-Type: application/json

{}

HTTP/1.1 409 Conflict
{
  "code": "duplicate_entry",
  "detail": "Такая заявка уже подана."
}
~~~

### 16. POST /api/entries/11/approve/

Пользователь — runner_http. HTTP **403**.

~~~http
POST /api/entries/11/approve/ HTTP/1.1
Authorization: Bearer <скрыто>
Content-Type: application/json

{}

HTTP/1.1 403 Forbidden
{
  "code": "forbidden",
  "detail": "Недостаточно прав для этой операции."
}
~~~

### 17. GET /api/events/7/entries/?status=pending

Пользователь — demo_organizer. HTTP **200**.

~~~http
GET /api/events/7/entries/?status=pending HTTP/1.1
Authorization: Bearer <скрыто>

HTTP/1.1 200 OK
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 11,
      "event_id": 7,
      "event": "Спринт",
      "applicant_id": 7,
      "applicant": "runner_http",
      "team_id": null,
      "team": null,
      "status": "pending",
      "created_at": "2026-12-17T22:09:24.767388+03:00"
    }
  ]
}
~~~

### 18. POST /api/entries/11/approve/

Пользователь — demo_organizer. HTTP **200**.

~~~http
POST /api/entries/11/approve/ HTTP/1.1
Authorization: Bearer <скрыто>
Content-Type: application/json

{}

HTTP/1.1 200 OK
{
  "id": 11,
  "event_id": 7,
  "event": "Спринт",
  "applicant_id": 7,
  "applicant": "runner_http",
  "team_id": null,
  "team": null,
  "status": "approved",
  "created_at": "2026-12-17T22:09:24.767388+03:00",
  "available": 0
}
~~~

### 19. POST /api/entries/11/approve/

Пользователь — demo_organizer. HTTP **409**.

~~~http
POST /api/entries/11/approve/ HTTP/1.1
Authorization: Bearer <скрыто>
Content-Type: application/json

{}

HTTP/1.1 409 Conflict
{
  "code": "invalid_transition",
  "detail": "Эту заявку уже нельзя изменить."
}
~~~

### 20. GET /api/entries/11/history/

Пользователь — runner_http. HTTP **200**.

~~~http
GET /api/entries/11/history/ HTTP/1.1
Authorization: Bearer <скрыто>

HTTP/1.1 200 OK
{
  "count": 2,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 20,
      "entry": 11,
      "actor": {
        "id": 7,
        "username": "runner_http"
      },
      "old_status": null,
      "new_status": "pending",
      "reason": "",
      "changed_at": "2026-12-17T22:09:24.767388+03:00"
    },
    {
      "id": 21,
      "entry": 11,
      "actor": {
        "id": 2,
        "username": "demo_organizer"
      },
      "old_status": "pending",
      "new_status": "approved",
      "reason": "",
      "changed_at": "2026-12-17T22:09:24.811675+03:00"
    }
  ]
}
~~~

## 3. Публикация результата и общая статистика

Для этого сценария до запуска сервера подготовлен отдельный забег, который уже начался. Единственный участник допущен.

### 21. GET /api/events/6/results/

Пользователь — гость. HTTP **404**.

~~~http
GET /api/events/6/results/ HTTP/1.1

HTTP/1.1 404 Not Found
{
  "code": "not_found",
  "detail": "Объект или страница не найдены."
}
~~~

### 22. POST /api/events/6/finish/

Пользователь — demo_organizer. HTTP **409**.

~~~http
POST /api/events/6/finish/ HTTP/1.1
Authorization: Bearer <скрыто>
Content-Type: application/json

{}

HTTP/1.1 409 Conflict
{
  "code": "incomplete_protocol",
  "detail": "Заполните результаты всех допущенных участников."
}
~~~

### 23. PUT /api/entries/10/result/

Пользователь — demo_organizer. HTTP **201**.

~~~http
PUT /api/entries/10/result/ HTTP/1.1
Authorization: Bearer <скрыто>
Content-Type: application/json

{"place": 1, "performance": "00:03:28"}

HTTP/1.1 201 Created
{
  "id": 3,
  "entry_id": 10,
  "name": "demo_anna",
  "place": 1,
  "performance": "00:03:28"
}
~~~

### 24. POST /api/events/6/finish/

Пользователь — demo_organizer. HTTP **200**.

~~~http
POST /api/events/6/finish/ HTTP/1.1
Authorization: Bearer <скрыто>
Content-Type: application/json

{}

HTTP/1.1 200 OK
{
  "id": 6,
  "title": "Контрольный забег",
  "organizer_id": 2,
  "organizer": {
    "id": 2,
    "username": "demo_organizer"
  },
  "sport": {
    "id": 1,
    "name": "Бег"
  },
  "venue": {
    "id": 1,
    "name": "Стадион «Юность»",
    "address": "ул. Мира, 1"
  },
  "format": "individual",
  "deadline": "2026-12-15T10:00:00+03:00",
  "starts_at": "2026-12-16T10:00:00+03:00",
  "capacity": 1,
  "available": 0,
  "status": "finished"
}
~~~

### 25. GET /api/events/6/results/

Пользователь — гость. HTTP **200**.

~~~http
GET /api/events/6/results/ HTTP/1.1

HTTP/1.1 200 OK
{
  "format": "individual",
  "results": [
    {
      "id": 3,
      "entry_id": 10,
      "name": "demo_anna",
      "place": 1,
      "performance": "00:03:28"
    }
  ]
}
~~~

### 26. PUT /api/entries/10/result/

Пользователь — demo_organizer. HTTP **409**.

~~~http
PUT /api/entries/10/result/ HTTP/1.1
Authorization: Bearer <скрыто>
Content-Type: application/json

{"place": 1, "performance": "00:03:28"}

HTTP/1.1 409 Conflict
{
  "code": "invalid_transition",
  "detail": "Протокол доступен после старта и до публикации итогов."
}
~~~

### 27. GET /api/stats/

Пользователь — demo_admin. HTTP **200**.

~~~http
GET /api/stats/ HTTP/1.1
Authorization: Bearer <скрыто>

HTTP/1.1 200 OK
{
  "users": 7,
  "teams": 2,
  "events": {
    "total": 7,
    "capacity": 48,
    "draft": 1,
    "published": 3,
    "finished": 3
  },
  "entries": {
    "total": 11,
    "pending": 1,
    "approved": 8,
    "rejected": 1,
    "withdrawn": 1
  },
  "personal_results": 3,
  "matches": 1
}
~~~

Все 27 запросов вернули ожидаемые HTTP-коды.
