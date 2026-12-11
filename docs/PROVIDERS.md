# Провайдеры и агрегация данных (`backend/app/providers` & `services`)

Документ объясняет, как API-сервис общается с внешними сайтами/балансерами, склеивает результаты, разделяет сезоны и лениво догружает потоки.

---

## 1. Модель провайдера (`BaseProvider` и `RawAnimeHit`)

Каждый адаптер в `backend/app/providers/` наследуется от `BaseProvider` (`backend/app/providers/base.py`):

- `provider_id`: уникальный строковый идентификатор (`"aniliberty"`, `"yummyanime"`, `"kodik"`, `"shikimori"`, `"jikan"`, `"allanime"`, `"demo"`).
- `is_metadata_only`: `True` для источников без видео (`shikimori`, `jikan`), которые только обогащают описание, постер, жанры и рейтинг.
- `is_configured()`: возвращает `True`, если провайдер включён в `config.toml` и у него есть необходимые ключи (например, `KODIK_API_TOKEN` для `kodik`).
- `search(query, client, limit, page, genre_ids, genre_names, genre_mode) -> List[RawAnimeHit]`: быстрый поиск или выдача каталога с пагинацией.
- `get_by_id(external_id, client) -> Optional[RawAnimeHit]`: получение полной карточки конкретного релиза.

`RawAnimeHit` — промежуточный контейнер, в котором провайдер отдаёт:
- идентификаторы (`external_id`, `shikimori_id`, `mal_id`),
- названия (`title`, `title_orig`, `title_en`, `aliases`),
- метаданные (`year`, `kind`, `status`, `rating`, `total_episodes`, `poster_url`, `description`, `description_en`, `genres`),
- список `StreamOffer` (каждый оффер — один сервер/плеер с его озвучками, сериями и качеством).

---

## 2. Подключённые провайдеры

| Провайдер | Файл | Тип | Как работает |
| :--- | :--- | :--- | :--- |
| **AniLiberty** | `aniliberty.py` | Прямой HLS (`.m3u8`) | Ищет через `/app/search/releases` или листает `/anime/catalog/releases?page=...`; при открытии тайтла догружает серии из `/anime/releases/{id}` (`1080p`/`720p`/`480p`, skip OP/ED) и франшизу из `/anime/franchises/release/{id}` |
| **YummyAnime** | `yummyanime.py` | Мультиплеер (`iframe`) + жанры | Ищет/листает `/anime` (`offset`, `genres`, `sort=top`); при открытии тайтла запрашивает `/anime/{id}/videos` (группируя потоки по плеерам: Kodik, CVH, Aksor и др. с их озвучками, качество управляется внутри встроенного плеера) и `/anime/{id}` (`viewing_order`); отдаёт каталог жанров `/anime/genres` |
| **Kodik** | `kodik.py` | Прямой API (`iframe`) | Активен только при наличии `KODIK_API_TOKEN` в `.env`; группирует переводы по `shikimori_id`/названию и строит ссылки на все серии (переключение качества внутри iframe-плеера) |
| **Shikimori** | `shikimori.py` | Метаданные | Дополняет русские названия, постеры, описания (очищая BB-теги), рейтинги и `shikimori_id` |
| **Jikan (MAL)** | `jikan.py` | Метаданные (EN) | Дополняет `title_en` и `description_en` (`synopsis`) для английской локализации |
| **AllAnime** | `allanime.py` | EN Sub/Dub | Отключён в `config.toml` по умолчанию (`enabled = false`) |
| **Demo** | `demo.py` | Тестовые HLS/MP4 | Используется только при `ENABLE_DEMO_PROVIDER=true`; автоматически скрывается `AnimeAggregator`, если у тайтла найден хотя бы один реальный источник |

---

## 3. Двухфазная агрегация в `AnimeAggregator`

Чтобы поиск не делал лишних десятков запросов на каждый тайтл, работа разделена на две фазы (`backend/app/services/aggregator.py`):

### Фаза 1: Поиск / каталог (`search`)
1. Параллельно через `asyncio.gather` запускается `p.search(...)` у всех настроенных провайдеров.
2. Результаты группируются в `_merge_hits(...)` в единые карточки `AnimeDetail` (с заглушками `StreamOffer` без тяжёлых списков серий для AniLiberty/YummyAnime).
3. Если у карточки есть реальные источники и запрос не `demo`/`test`, демо-офферы отбрасываются.
4. Применяется фильтр `genre_mode` (`all` — все выбранные жанры обязательны, `any` — хотя бы один) и дедупликация итоговых `AnimeSummary`.
5. Карточки кэшируются в `_detail_cache` с TTL (`ranking.cache_ttl_seconds = 180`).

### Фаза 2: Ленивое обогащение при открытии (`get_detail` → `_enrich_detail`)
Когда пользователь кликает по карточке (`GET /api/anime/{anime_id}`):
1. Если `episodes_by_voice` ещё не загружен:
   - для `aniliberty:{rid}` вызывается `aniliberty.get_by_id(rid, client)` (приходят все серии и прямые `.m3u8`);
   - для `yummyanime:{yid}` вызывается `yummyanime.fetch_player_offers(yid, client)` (плейсхолдер разворачивается в несколько отдельных строк `StreamOffer` — по одной на каждый реальный плеер: Kodik, CVH, Aksor и др.).
   - Если `yummyanime` не попал в исходную выдачу поиска для данного тайтла (`ya_anime_ids` пуст), `_enrich_detail` делает точечный добор на `YummyAnime` по названию, году и маркеру сезона, чтобы подтянуть дополнительные плееры и полный граф франшизы.
2. Одновременно подтягиваются связанные сезоны из всех доступных источников:
   - `aniliberty.fetch_franchise(rid, client)`
   - `yummyanime.fetch_viewing_order(yid, client)`
   - `shikimori.fetch_related(shiki_id, client)` (при наличии `shikimori_id` и отсутствии `ya_anime_ids`)
   Алгоритм `build_franchise_seasons` (`backend/app/services/seasons.py`) объединяет списки от `AniLiberty` и `YummyAnime` (по `shiki_id`, типу, году, маркеру части `[ТВ-2]`/`Часть N` и сходству названий), отфильтровывает невышедшие анонсы (`year == 0` / `anons`), рекапы/компиляции, альтернативные истории и пре-ребутные OVA, сортирует строго хронологически и выставляет сквозную нумерацию `1..N`, сохраняя `_season_hints` для мгновенного переключения.
3. Повторно снимаются/подставляются пинги и выполняется `rank_offers`, после чего результат сохраняется в кэш с флагом `enriched=True`.

---

## 4. Дедупликация названий и защита сезонов

Чтобы объединить один и тот же тайтл с разных сайтов, но **не склеить разные сезоны**, используются следующие правила:

1. **Нормализация (`normalize_title`)**: переводит строку в нижний регистр, `ё → е`, вырезает `[...]` и `(...)`, удаляет квалификаторы (`tv`, `ova`, `ona`, `special`, `movie`, `тв`, `фильм`, `сезон`, `season`) и пунктуацию.
2. **Маркер сезона (`extract_season_marker`)**: извлекает номер сезона/части из конца названия или конструкций `Сезон 2`, `Season 2`, `Part 2`, римских цифр `II`, `III`, `IV`.
3. **Жёсткие запреты на слияние в `_merge_hits`**:
   - разные `shikimori_id` (`42310 != 61990`) не сливаются никогда;
   - разные `mal_id` не сливаются никогда;
   - разные `extract_season_marker` (например, `None` vs `"2"`) не сливаются никогда.
4. **Совпадение в пределах одного сезона**:
   - совпадение `shikimori_id` или `mal_id`;
   - совпадение группы синонимов из `backend/app/data/title_aliases.json` (`canonical_alias_key`, только если не задан другой сезон);
   - нечёткое совпадение токенов `titles_fuzzy_match` (коэффициент Жаккара `>= 0.78`, где **однозначные цифры сохраняются** и любые различия числовых токенов запрещают слияние).

---

## 5. Как добавить новый провайдер

1. Создайте файл `backend/app/providers/my_provider.py` с классом `MyProvider(BaseProvider)`.
2. Реализуйте `search(...)` (обязательно учитывайте `page` и возвращайте пустой список при `page > 1`, если источник не поддерживает пагинацию, чтобы избежать повторов при бесконечном скролле) и при необходимости `get_by_id(...)`.
3. Заполните в `RawAnimeHit` как можно больше идентификаторов (`shikimori_id`, `mal_id`, `title_orig`, `title_en`), чтобы `AnimeAggregator` корректно склеил релиз с существующими карточками.
4. Для каждого `StreamOffer` укажите корректный `ping_probe_url` (желательно CDN-хост видео или домен плеера) и `direct_to_origin=True`.
5. Зарегистрируйте провайдер в `AnimeAggregator.__init__` (`backend/app/services/aggregator.py`) и добавьте секцию `[providers.my_provider]` в `config.toml`.
6. Покройте новый адаптер/сценарий тестом в `backend/tests/test_api.py` и обновите таблицу в `docs/PROVIDERS.md`.
