# Мониторинг и наблюдаемость

Принцип: **никаких пользовательских данных**. В логи, метрики и Sentry попадают только
метаданные (маршрут, статус, время, провайдер/модель, число токенов). Тексты самооценки,
query-строки, IP и заголовки не логируются и не отправляются.

## Что уже есть в коде

| Что | Где | Зачем |
|---|---|---|
| JSON-логи в stdout (`request`, `boot`) | `app/observability.py` | Render Logs; поиск по `status`, `duration_ms`, `request_id` |
| Заголовок `X-Request-ID` | middleware | связать жалобу пользователя с логом |
| Событие `boot` с `boot_seconds` | `app/main.py` | видно каждый холодный старт |
| `GET /api/metrics` (Bearer `METRICS_TOKEN`) | `app/routes/api.py` | запросы/статусы, p50/p95, токены, оценка стоимости LLM, расход `ASSESS_DAILY_CAP`, uptime |
| Sentry (если задан `SENTRY_DSN`) | `init_sentry()` | исключения без PII (`send_default_pii=False`, тела запросов/локальные переменные отключены) |

Метрики хранятся в памяти процесса и сбрасываются при рестарте/холодном старте. Оценка
стоимости приблизительная (таблица цен в `observability.py`), это сигнал бюджета, а не счёт.
`/api/health` не попадает в логи при 200, чтобы пинги не засоряли их.

## Что нужно сделать вручную (только вы)

1. **Render → performanceassistant-api → Settings → Health Check Path** = `/api/health`
   (уже прописано в `render.yaml`, но для существующего сервиса задаётся вручную).
2. **Env vars на backend-сервисе:** `METRICS_TOKEN` (длинная случайная строка) и,
   по желанию, `SENTRY_DSN`. Секреты не коммитить.
3. **Uptime-монитор (бесплатно):** UptimeRobot или Better Stack, проверка
   `https://<backend>.onrender.com/api/health` каждые 5 минут, алерт на email.
   Бонус: пинг раз в 5 минут держит free-инстанс тёплым (cold start на free plan наступает
   после ~15 минут простоя), но это расходует бесплатные часы Render. Учтите лимит.
   Добавьте второй монитор на `https://topperformer.onrender.com/` (фронтенд).
4. **Sentry (бесплатный Developer plan):** создайте проект Python/FastAPI, скопируйте DSN
   в `SENTRY_DSN`. Алерт «new issue» на email.
5. **Лимиты LLM на стороне провайдера:** в OpenAI → Billing задайте monthly budget и
   email-алерты; это основной защитный барьер поверх `ASSESS_DAILY_CAP`.

## Как смотреть

```bash
curl -s -H "Authorization: Bearer $METRICS_TOKEN" https://<backend>.onrender.com/api/metrics | jq
```

Полезные поля: `daily_cap.used_today`, `llm.est_cost_usd`, `llm.calls` (ключи вида
`openai:gpt-4o-mini:http_429` показывают сбои провайдера), `latency_ms["/api/assess"].p95`,
`first_request_ms` (время первого запроса после старта).
