# Взаимодействие UI ↔ API (`frontend` ↔ `backend`)

Документ описывает контракты API, жизненный цикл запросов от интерфейса к FastAPI и принципы клиентского плеера и замера пинга.

---

## 1. Эндпоинты FastAPI (`/api`)

Все роуты определены в `backend/app/api/routes.py`, модели — в `backend/app/schemas.py`.

| Метод и путь | Параметры / Тело | Ответ | Назначение |
| :--- | :--- | :--- | :--- |
| `GET /api/health` | — | `{status, app, env, providers_configured}` | Проверка работоспособности (используется в Docker `healthcheck`) |
| `GET /api/branding` | — | `BrandingResponse` | Отдаёт `branding`, `theme` и `seasonal` из `config.toml` / `.env` |
| `GET /api/ping` | `force: bool = false` | `PingResponse` | Запускает/возвращает серверный пинг (`HEAD` → fallback `Range GET`) всех включённых провайдеров (кэш 30 сек) |
| `GET /api/genres` | — | `GenresResponse` | Список всех жанров по группам (`groups`, `genres`, `featured`) |
| `GET /api/search` | `q`, `genre` (через запятую), `genre_mode` (`all` \| `any`), `page`, `limit` | `SearchResponse` | Поиск или обзор каталога (`Popular` при пустом `q`), дедупликация, пагинация (`has_more`) |
| `GET /api/anime/{anime_id}` | `anime_id` в path | `AnimeDetail` | Полные метаданные, лениво догруженные потоки/озвучки/серии (`offers`) и связанные сезоны (`seasons`) |
| `POST /api/select-best` | `SelectBestRequest` | `SelectBestResponse` | Ранжирование всех `offers` под клиентские замеры RTT, озвучку, качество и серию |

---

## 2. Поток работы интерфейса с API

### 2.1. Инициализация приложения (`App.tsx`, `useBranding.ts`, `useAnimeCatalog.ts`)
При монтировании хуки `useBranding`, `useAnimeCatalog` и `App` параллельно выполняют:
1. `GET /api/branding` (`useBranding`) → применяет CSS-переменные палитры (`applyThemeCss`: `--bg`, `--fg`, `--accent`, `--surface`, `--surface-elevated`, `--border`), сезонный стайлинг (`seasonal.enabled` + `seasonal.theme` через `data-season`), ставит `document.title`, инициализирует язык (`ru` / `en`, если не выбран в `localStorage`) и обновляет тематический SVG-фавикон (`updateThemedFavicon`).
2. `GET /api/genres` (`useAnimeCatalog`) → заполняет быстрые жанры (`featuredGenres`) и панель «Все жанры» (`AllGenresPanel`).
3. `refreshAllPings(false)` → получает список провайдеров с `GET /api/ping` и запускает браузерный замер RTT до каждого настроенного провайдера (`useClientPing`).
4. `runSearch("")` (`useAnimeCatalog`) → загружает первую страницу «Популярное».

> **Важно:** провайдеры со статусом `requires_token` (например, `kodik` без `KODIK_API_TOKEN`) скрываются в `Header.tsx`.
> **Адаптивность:** стили разбиты по модулям в `frontend/src/styles/`, а `responsive.css` адаптирует сетку каталога (2 колонки на мобильных), карточку тайтла в `AnimeDetailSidebar` (компактная шапка без огромной обложки), автоматически сворачивает панель пингов в `Header.tsx` при открытии тайтла и переводит `StreamingSourceTable` в сворачиваемый карточный вид без горизонтального переполнения.

### 2.2. Поиск, фильтры жанров и бесконечный скролл
- **Мульти-выбор жанров:** выбранные жанры передаются в `GET /api/search` как `genre=slug1,slug2` вместе с `genre_mode=all` (совпадение по всем жанрам сразу) или `genre_mode=any` (любой из выбранных).
- **Индикатор фильтров:** кнопка «Все жанры» в `SearchBar.tsx` при активных фильтрах (жанры, предпочитаемая озвучка, минимальное качество) остаётся на своём месте и меняется на `Фильтры: N` с крестиком быстрого сброса по наведению.
- **Бесконечный скролл (`AnimeGrid.tsx`):** `IntersectionObserver` с `rootMargin: "320px"` отслеживает нижний маркер списка и при `has_more === true` запрашивает `page + 1`, отфильтровывая дубли по `id` и нормализованному названию (`normKey`).

---

## 3. Гибридный замер пинга и авто-выбор сервера

```mermaid
sequenceDiagram
    participant UI as Браузер (useClientPing)
    participant API as FastAPI (/api/anime, /api/select-best)
    participant CDN as CDN первоисточника

    UI->>API: GET /api/anime/{id}
    API-->>UI: offers[] с ping_probe_url и server_ping_ms
    par Замер реального RTT до каждого сервера
        UI->>CDN: fetch(ping_probe_url, {mode: "no-cors", cache: "no-store"})
        CDN-->>UI: Opaque response (performance.now() delta ms)
    end
    UI->>API: POST /api/select-best {anime_id, client_pings, preferred_voice, min_quality}
    API-->>UI: ranked_offers[] + best_offer_id + reason
```

### Принцип `measureBrowserRtt` (`frontend/src/api/client.ts`)
- Браузер делает `GET` с `mode: "no-cors"` и `cache: "no-store"` (с таймаутом `3200 мс`) на `ping_probe_url` каждого сервера (включая реальный CDN-хост `.m3u8` потока, если он известен).
- Даже если CDN не отдаёт CORS-заголовки для `favicon.ico`, `no-cors` возвращает opaque-ответ и даёт точное время TCP/TLS/HTTP-соединения именно **от клиента до CDN**.
- Если браузерный замер заблокирован или не удался, интерфейс автоматически откатывается на `server_ping_ms` (помечается в таблице как `прокси` вместо `клиент`).

### Формула ранжирования `rank_offers` (`backend/app/services/selector.py`)
Для каждого `StreamOffer` вычисляется оценка (0–100+):
- **Пинг (`weight_ping = 0.35`)**: `1 / (1 + ping_ms / 180)`. Приоритет у клиентского RTT из `client_pings`, fallback на `server_ping_ms`.
- **Качество (`weight_quality = 0.30`)**: `max_quality / max_res_available` (с понижением `* 0.45`, если ниже `min_quality`).
- **Серии (`weight_episodes = 0.25`)**: `episodes_count / max_eps_available` (с понижением `* 0.25`, если отсутствует `target_episode`).
- **Озвучка (`weight_dub_match = 0.10`)**: `1.0` при совпадении `preferred_voice` (и автоматический выбор этой озвучки в `selected_voice`).
- Небольшой бонус `+0.03` для прямых потоков `hls` / `mp4` перед `iframe`; статус `offline` или `requires_token` снижает итоговый балл на порядок.

---

## 4. Универсальный плеер (`UniversalPlayer.tsx`)

1. **Прямой поток HLS (`.m3u8`)**: подключается через `hls.js` (`Hls.isSupported()`) напрямую к URL первоисточника (или через нативный `<video>` на Safari). Внешние кнопки переключения качества (`1080p` / `720p` / `480p`) отображаются и работают для прямых `hls` / `mp4` потоков; при смене качества текущая позиция воспроизведения сохраняется.
2. **Прямой MP4**: передаётся напрямую в `<video src={url} />`.
3. **Skip OP/ED**: если источник (например, AniLiberty) вернул `skip_opening` / `skip_ending`, при попадании `currentTime` в интервал появляется кнопка пропуска.
4. **Embed `iframe`**: для балансеров (YummyAnime: Kodik, CVH, Aksor и др., а также прямой Kodik API) рендерится `<iframe src={iframe_url} />` напрямую от первоисточника. Так как внешнее переключение качества для кросс-доменных `iframe` невозможно, вместо фиктивных кнопок качества отображается плашка «Качество: внутри плеера».
5. **Индикатор маршрута**: над плеером отображается реальный домен источника и измеренная задержка: `Клиент ── XXms ──▶ origin-host`.

---

## 5. Локализация (`RU` / `EN`)

- Словарь UI вынесен в `frontend/src/i18n/translations.ts` (`TRANSLATIONS.ru` и `TRANSLATIONS.en`).
- Переключатель `RU / EN` находится в `Header.tsx`, сохраняет выбор в `localStorage` (`gorlex_lang`).
- `pickTitle()` и `pickDescription()` при `lang === "en"` переключают карточки и страницу тайтла на `title_en` и `description_en` (с фоллбэком на `title_orig` / `title` / `description`, если провайдер не вернул английский перевод).
