# svo-benefits-api

API-сервис для выдачи и администрирования льгот из PostgreSQL.

## Стек
- Python 3.12
- FastAPI
- SQLAlchemy 2
- Alembic
- PostgreSQL
- Pydantic v2

## Переменные окружения

Скопируйте пример и поправьте под себя:

```bash
cp .env.example .env
```

Минимально важные переменные:
- `DATABASE_URL`
- `LLM_PROVIDER` (`proxyapi`, `openai` или `ollama`)
- если `LLM_PROVIDER=proxyapi`: `PROXYAPI_API_KEY`, `PROXYAPI_MODEL`, `PROXYAPI_BASE_URL`
- если `LLM_PROVIDER=openai`: `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL`
- если `LLM_PROVIDER=ollama`: `OLLAMA_BASE_URL`, `OLLAMA_MODEL`

## Получение списка льгот

Публичный endpoint:

`GET /api/v1/benefits`

Пример запроса:

```bash
curl "http://localhost:8000/api/v1/benefits?limit=20&offset=0"
```

Примеры с фильтрами:

```bash
curl "http://localhost:8000/api/v1/benefits?level=regional&limit=50"
curl "http://localhost:8000/api/v1/benefits?q=ипотека"
curl "http://localhost:8000/api/v1/benefits?category=housing&region=Республика%20Мордовия"
```

Поддерживаемые query-параметры:
- `limit`
- `offset`
- `q`
- `category`
- `level`
- `role`
- `serviceStatus`
- `region`
- `requiresDisability`
- `requiresVeteranStatus`
- `requiresInjury`
- `requiresLoanOrCredit`
- `requiresOwnHousing`
- `minChildrenCount`
- `propertyAny`

Формат ответа:

```json
{
  "items": [
    {
      "id": 123,
      "title": "Ежемесячная денежная выплата",
      "shortDescription": "Ежемесячная выплата для участника СВО при наличии права на федеральную меру поддержки.",
      "fullDescription": "Подробное описание льготы, условий получения, ограничений и порядка оформления.",
      "category": "financial",
      "level": "federal",
      "allowedRoles": ["participant"],
      "allowedServiceStatuses": ["active", "veteran"],
      "requiresDisability": false,
      "requiresVeteranStatus": false,
      "requiresInjury": false,
      "requiresLoanOrCredit": false,
      "requiresOwnHousing": false,
      "minChildrenCount": 0,
      "requiredPropertiesAny": [],
      "requiredRegion": null,
      "region": null,
      "requiredDocuments": ["паспорт", "удостоверение участника СВО"],
      "processingTime": "10 рабочих дней",
      "sourceLink": "Федеральные/1.docx"
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

Получение одной льготы по `id`:

```bash
curl "http://localhost:8000/api/v1/benefits/123"
```

## Импорт льгот из DOCX через ИИ

Админ endpoint:

`POST /api/v1/admin/benefits/import-docx-folder`

Тело запроса:

```json
{
  "folder_path": "D:/данные/Льготы"
}
```

Поддерживаемая структура:

```text
Льготы/
  Федеральные льготы/
    1.docx
    2.docx
  Региональные льготы/
    Республика Мордовия/
      1.docx
      2.docx
    Донецкая Народная Республика/
      1.docx
      2.docx
```

Правила импорта:
- каждый `.docx` читается и отправляется в ИИ для извлечения структуры льготы;
- уровень (`federal`/`regional`) определяется по первой папке;
- для региональных льгот регион берется из имени вложенной папки;
- повторный импорт обновляет запись по `source_link` (относительный путь файла).

Пример для ProxyAPI:
- `LLM_PROVIDER=proxyapi`
- `PROXYAPI_API_KEY=<ваш ключ>`
- `PROXYAPI_BASE_URL=https://api.proxyapi.ru/openai/v1`
- `PROXYAPI_MODEL=gpt-4o-mini`

Пример для Ollama в Docker:
- `LLM_PROVIDER=ollama`
- `OLLAMA_BASE_URL=http://host.docker.internal:11434`
- `OLLAMA_MODEL=second_constantine/yandex-gpt-5-lite:8b`

Если видите ошибку про CUDA memory в Ollama:
- `OLLAMA_NUM_GPU=0` (принудительно CPU)
- или оставьте `OLLAMA_NUM_GPU=-1` и `OLLAMA_CPU_FALLBACK_ON_GPU_OOM=true` для авто-fallback.

Логирование ответов модели в файлы:
- `AI_RESPONSE_LOG_ENABLED=true`
- `AI_RESPONSE_LOG_DIR=logs/ai_responses`

## Тестовый импорт с pravo.gov.ru

Добавлен тестовый endpoint для загрузки льготы по ссылке на опубликованный правовой акт:

`POST /api/v1/admin/benefits/import-pravo-url`

Пример запроса:

```bash
curl -X POST "http://localhost:8000/api/v1/admin/benefits/import-pravo-url" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "http://publication.pravo.gov.ru/document/0001202504210021",
    "level": "federal"
  }'
```

Что делает endpoint:
- загружает страницу документа с `publication.pravo.gov.ru`;
- пытается извлечь основной текст из HTML;
- если находит PDF-версию, пытается извлечь текст и из PDF;
- передает полученный текст в тот же AI-импорт, что используется для `.docx`;
- сохраняет или обновляет льготу в БД по `source_link`, равному URL документа.

## Браузерная админка документов

Для менеджеров добавлена простая веб-админка сервиса:

`http://localhost:8000/api/v1/admin/benefits/documents-ui`

Что умеет:
- загружать новый `.docx` документ;
- заменять существующий документ по тому же имени;
- импортировать один документ в БД сразу после загрузки;
- импортировать уже существующий документ из списка;
- выбирать страницу опубликованного закона по URL и импортировать льготу прямо из админки;
- запускать импорт всех документов из папки.

Для импорта со страницы закона в админке нужно:
- открыть `http://localhost:8000/api/v1/admin/benefits/documents-ui`;
- вставить ссылку вида `http://publication.pravo.gov.ru/document/...`;
- выбрать уровень льготы (`federal` или `regional`);
- для региональной льготы указать регион;
- нажать `Импортировать по ссылке`.

Важно:
- API-контейнер должен иметь доступ на запись к папке `BENEFITS_DOCS_ROOT`;
- в `docker-compose.yml` папка с льготами примонтирована в `/data/benefits` без режима `read-only`.

## Браузерная админка БД

В `docker-compose` добавлен Adminer, это веб-интерфейс для PostgreSQL по аналогии с phpMyAdmin.

Запуск:

```bash
docker compose up -d
```

Открыть в браузере:

`http://localhost:8081`

Параметры входа:
- System: `PostgreSQL`
- Server: `db`
- Username: `postgres`
- Password: `postgres`
- Database: `benefits`

Таблица с льготами:
- `benefits`
