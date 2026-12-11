# Архитектура `gorlex-anime-proxy`

## 1. Главная идея

`gorlex-anime-proxy` работает как **умный каталог и маршрутизатор**, а не как видеоретранслятор:

1. Пользователь вводит запрос или выбирает жанры в веб-интерфейсе.
2. Бэкенд на **FastAPI** параллельно опрашивает подключённые источники аниме, склеивает дубли одного и того же сезона, подтягивает метаданные (постер, описание на RU/EN, рейтинг, жанры) и отдаёт список тайтлов.
3. При открытии тайтла бэкенд догружает полные списки серий, озвучек и прямые URL потоков (`.m3u8`, `.mp4` или `iframe` первоисточника), а также связанные сезоны франшизы.
4. **Браузер клиента напрямую** измеряет задержку (RTT) до CDN/серверов каждого найденного источника и отправляет замеры на `POST /api/select-best`.
5. Бэкенд ранжирует серверы по пингу до клиента, качеству, полноте серий и выбранной озвучке; плеер воспроизводит видео **напрямую с первоисточника (`Клиент → Первоисточник`)**, не гоняя медиа-трафик через ваш сервер.

```mermaid
flowchart LR
    U["Браузер пользователя<br/>(React + hls.js)"] -->|1. Поиск / Детали / Выбор сервера| API["FastAPI Backend<br/>(:8000)"]
    API -->|2. Параллельный парсинг метаданных и ссылок| P["Провайдеры<br/>(AniLiberty, YummyAnime, Kodik, Shikimori, Jikan)"]
    U -.->|3. Замер реального RTT no-cors| CDN["CDN / Серверы первоисточников"]
    U ==>|4. Прямой видеопоток .m3u8 / .mp4 / iframe| CDN
```

---

## 2. Структура репозитория

```text
gorlex-proxy-anime/
├── config.toml                 # Брендинг, палитра, веса ранжирования, провайдеры
├── .env / .env.example         # Секреты (токены), порт, CORS, флаг демо-провайдера
├── Dockerfile                  # Multi-stage сборка: Vite build + FastAPI runtime (:8000)
├── docker-compose.yml          # Прод-конфигурация единого контейнера (ENABLE_DEMO_PROVIDER=false)
├── start_dev.bat               # Локальный запуск для Windows (CRLF + ASCII)
├── docs/                       # Документация проекта
├── backend/
│   ├── requirements.txt
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py             # FastAPI app, lifespan, CORS, HTTP-логирование, раздача SPA
│   │   ├── config.py           # Загрузка .env + config.toml в AppSettings
│   │   ├── schemas.py          # Pydantic-модели API
│   │   ├── api/routes.py       # Роуты /api/*
│   │   ├── data/
│   │   │   └── title_aliases.json
│   │   ├── providers/          # Адаптеры источников (BaseProvider и реализации)
│   │   └── services/
│   │       ├── aggregator.py   # Поиск, слияние, жанры, TTL-кэш, обогащение деталей
│   │       ├── ping.py         # Серверная проверка доступности и fallback-пинг
│   │       ├── seasons.py      # Склейка, фильтрация и хронологическая сортировка сезонов
│   │       └── selector.py     # Взвешенный подбор оптимального сервера
│   └── tests/test_api.py
└── frontend/
    ├── public/favicon.svg      # Эмблема вкладки в цветах темы
    ├── index.html
    ├── package.json
    ├── vite.config.ts          # Dev-прокси /api -> http://127.0.0.1:8000
    └── src/
        ├── App.tsx             # Корневая сборка экранов и состояния приложения
        ├── main.tsx            # Точка входа React
        ├── index.css           # Агрегатор модульных таблиц стилей (./styles/*.css)
        ├── api/client.ts       # API-клиент и measureBrowserRtt()
        ├── constants/defaults.ts # Значения по умолчанию, фильтры, параметры снежинок/гирлянды
        ├── utils/              # theme.ts (CSS-переменные и favicon), text.ts (нормализация, хосты, пинг)
        ├── hooks/              # useBranding.ts, useAnimeCatalog.ts, useClientPing.ts
        ├── i18n/translations.ts
        ├── types/anime.ts
        ├── styles/             # Модульный CSS: variables, base, header, seasonal, search,
        │                       # genres, grid, workspace, player, table, footer, responsive
        └── components/         # Header, WinterGarland, WinterHeroEffects, BrandLogo, TtySpinner,
                                # SearchBar, AllGenresPanel, AnimePoster, AnimeGrid,
                                # AnimeDetailSidebar, SeasonsBar, AnimeWorkspace,
                                # UniversalPlayer, StreamingSourceTable, Footer
```

---

## 3. Конфигурация, брендирование и секреты

Настройки разделены на два слоя в `backend/app/config.py` (`get_settings()`):

1. **`config.toml`** (не секретные настройки, коммитится в репозиторий):
   - `[branding]`: `name`, `short_name`, `tagline`, `tagline_en`, `logo_text`, `footer_note`, `footer_note_en`, `default_language`.
   - `[theme]`: базовые цвета по умолчанию — `background = "#4D3443"`, `foreground = "#F2E6EA"`, `accent = "#C98A9A"`, а также `surface`, `surface_elevated`, `border`.
   - `[seasonal]`: сезонный декор UI (`enabled = true/false`, `theme = "none" | "winter" | "halloween" | "summer"`). Для `winter` добавляются шапка на логотип, гирлянда в шапке и снежок на строке поиска.
   - `[ranking]`: веса скоринга (`weight_ping`, `weight_quality`, `weight_episodes`, `weight_dub_match`), `ping_timeout_ms`, `cache_ttl_seconds`.
   - `[providers.<id>]`: `enabled`, `display_name`, `base_url`, `cdn_probe_url`, `language`, `stream_type`, `priority`, `requires_token`.
2. **`.env`** (секреты и переопределения окружения, в `.gitignore`):
   - `KODIK_API_TOKEN`, `SHIKIMORI_TOKEN`, `SHIKIMORI_USER_AGENT`
   - `APP_ENV`, `API_HOST`, `API_PORT`, `LOG_LEVEL`, `CORS_ORIGINS`
   - `ENABLE_DEMO_PROVIDER` (`true` для локальной отладки, `false` в Docker-проде)
   - Опциональные переопределения брендинга, темы и сезонного стайлинга: `BRAND_NAME`, `BRAND_TAGLINE`, `BRAND_TAGLINE_EN`, `BRAND_FOOTER_NOTE`, `BRAND_FOOTER_NOTE_EN`, `THEME_BACKGROUND`, `THEME_FOREGROUND`, `THEME_ACCENT`, `SEASONAL_ENABLED`, `SEASONAL_THEME`.

На старте фронтенд запрашивает `GET /api/branding`, применяет CSS-переменные (`--bg`, `--fg`, `--accent`, `--surface`, `--surface-elevated`, `--border`), обновляет `document.title`, выставляет атрибут `data-season` на `.app-shell` и динамически перерисовывает SVG-фавикон (включая сезонный элемент) в цветах текущей темы.

---

## 4. Деплой и локальная разработка

### Локальный запуск (`start_dev.bat`)
- Создаёт `.env` из `.env.example` при отсутствии, поднимает `backend\.venv`, устанавливает зависимости Python и Node.
- Запускает `uvicorn app.main:app --reload` на `127.0.0.1:8000` в отдельном окне с консольными логами и `vite` на `localhost:5173` (проксирует `/api` на `:8000`).
- **Важно:** `start_dev.bat` должен храниться строго в кодировке ASCII с переводами строк `CRLF` (`\r\n`).

### Продакшен Docker (под внешний reverse-proxy)
- Используется единый multi-stage `Dockerfile`:
  - Stage 1 (`node:22-alpine`): собирает `frontend/dist` через `npm run build`.
  - Stage 2 (`python:3.12-slim`): устанавливает `backend/requirements.txt`, копирует `backend/app`, `config.toml` и `frontend/dist`, запускает `uvicorn` на порту `8000` с `--proxy-headers --forwarded-allow-ips *`.
- FastAPI (`backend/app/main.py`) сам раздаёт `/assets/*` и SPA-фоллбэк `index.html`, если `frontend/dist` существует на диске.
- Встроенного reverse-proxy в контейнере нет: предполагается, что на хосте перед приложением стоит внешний reverse-proxy (HTTPS/терминация TLS, доменная маршрутизация), который пробрасывает трафик на порт `8000` контейнера `gorlex-anime-proxy`.
- Флаг `--proxy-headers --forwarded-allow-ips *` у `uvicorn` позволяет FastAPI корректно учитывать `X-Forwarded-*` заголовки от внешнего reverse-proxy.
- В `docker-compose.yml` принудительно задано `ENABLE_DEMO_PROVIDER=false` и `APP_ENV=production`.
