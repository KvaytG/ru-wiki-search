
# ru-wiki-search

[![US](https://kvaytg.ru/common/flags/us-21x16.svg) English](README.md) | ![RU](https://kvaytg.ru/common/flags/ru-21x16.svg) **Русский**

![Python 3.10](https://img.shields.io/badge/Python-3.10-blue) ![PolyForm License](https://img.shields.io/badge/License-PolyForm-blue) [![Sponsor](https://img.shields.io/badge/Поддержать-%E2%9D%A4-red)](https://kvaytg.ru/donate.php?lang=ru)

Библиотека для быстрого локального поиска по заголовкам Русской Википедии с поддержкой нечеткого сопоставления и автоматическим извлечением кратких описаний.

```python
from wiki_search import WikiSearcher

with WikiSearcher('your-email@example.com') as searcher:
    result = searcher.search('Великого шелкового пути')

    if result:
        print(f'Заголовок: {result.title}')  # Великий шёлковый путь
        print(f'Ссылка: {result.url}')       # https://ru.wikipedia.org/wiki/Великий_шёлковый_путь
        print(f'Суть: {result.summary}')     # Великий шёлковый путь — караванная дорога, связывавшая Восточную Азию...
```

Несколько ответов или только заголовки:
```python
searcher.search_many('Пушкин', limit=5)   # до 5 разных статей (редиректы на одну статью схлопываются)
searcher.suggest('Пушкин', limit=5)       # лучшие заголовки из локального индекса, без запросов в сеть
```

Поля `SearchResult`: `title` (заголовок статьи после редиректов), `url`, `summary`, `matched_title` (что совпало в локальном индексе), `description` (короткое описание из Викиданных) и `is_disambiguation`. Доступ как к словарю (`result["title"]`) сохранён.

Если страница лучшего заголовка уже удалена, `search()` пробует следующего кандидата. С `skip_disambiguation=True` он так же пропускает страницы значений (страница значений возвращается, только если ничего другого нет). «Не найдено» даёт `None`, сетевые сбои — исключение `WikiApiError`.

Параметры: `WikiSearcher(email=None, *, user_agent=None, data_dir=None, ranking=None, summary_sentences=2, max_summary_chars=None, fallback_candidates=5, skip_disambiguation=False, session=None, load_index=True, ...)`.
Вместо e-mail можно передать `user_agent="MyApp/1.0 (contact@example.com)"`.

## 💾 Первый запуск и хранение индекса
При первом запуске библиотека скачивает дамп заголовков Википедии и строит локальный индекс SQLite. **Это занимает много времени** (каждый заголовок лемматизируется), и конструктор блокируется; если это неудобно, передайте `load_index=False` и вызовите `searcher.load()` позже. Происходит один раз.

- Индекс лежит в пользовательском кэше (`~/.cache/ru-wiki-search` в Linux), а не внутри пакета. Путь меняется параметром `data_dir=...` или переменной окружения `RU_WIKI_SEARCH_DATA_DIR`.
- Сборка атомарна: прерванная сборка (Ctrl+C, сбой, нет сети) не оставляет битого индекса, а следующий запуск продолжит со скачанного архива. Параллельные процессы синхронизируются файловой блокировкой.
- Индексируются заголовки из кириллицы, латиницы, цифр и знаков препинания (например, `Python`, `Wi-Fi`). Заголовки с другими письменностями пропускаются.
- `searcher.index_info()` возвращает дату дампа и размер. Индекс **не** обновляется автоматически: чтобы пересобрать его из свежего дампа, удалите каталог данных.

## 🎯 Подбор весов ранжирования (NDCG)
Заголовки ранжируются по формуле с несколькими весами (`RankingConfig`). Их можно подобрать под свои запросы:

```bash
pip install "ru-wiki-search[tune]"
python -m wiki_search.tuning --benchmark benchmarks/seed.jsonl --k 5 --trials 300 --output ranking.json
```
```python
from wiki_search import WikiSearcher, RankingConfig
searcher = WikiSearcher('your-email@example.com', ranking=RankingConfig.load('ranking.json'))
```
Бенчмарк — JSONL: `{"query": "москве", "relevant": {"Москва": 3, "Москва (значения)": 1}}` (градации релевантности, больше — лучше). Скрипт максимизирует NDCG@k на обучающей части бенчмарка (Optuna), показывает NDCG и Hit@1 на отложенной части, предупреждает об ожидаемых заголовках, которых нет в индексе, и сохраняет веса, только если на отложенной части результат не ухудшился (`--force` отменяет проверку). `benchmarks/seed.jsonl` (42 запроса) и `benchmarks/generated.jsonl` (152 запроса по группам: словоформы, порядок имени, омонимы, короткие слова, дефисы, латиница, «ё») написаны языковой моделью по памяти, без доступа к индексу. Файлов можно передать несколько (`--benchmark benchmarks/seed.jsonl benchmarks/generated.jsonl`, склеивать не нужно). Сначала очистите их флагом `--write-pruned benchmarks/all.pruned.jsonl` (он уберёт заголовки, которых нет в вашем индексе; просмотрите выведенный список). В индексе есть и редиректы (`Альберт Эйнштейн` → `Эйнштейн, Альберт`), а `search()` разрешает их через API, поэтому любой редирект на верную статью — правильный ответ. Один раз запустите `python -m wiki_search.tuning --benchmark FILE --email you@example.com --expand-aliases OUT.jsonl` (нужен интернет), чтобы добавить поле `aliases`: метрика тогда считает статью один раз, какой бы из её заголовков ни оказался выше. Без этого редирект на верную статью засчитывается как промах. Файлы «чище» настоящих запросов, поэтому до того как доверять результату, дополните их реальными. Пока вы ничего не подбирали, веса по умолчанию остаются прежними.

## 📥 Установка
```bash
pip install git+https://github.com/KvaytG/ru-wiki-search.git
```

## ⬆️ Обновление с 1.2
- Индекс переехал из каталога пакета, а его формат изменился, поэтому он один раз пересоберётся. Старый `src/wiki_search/resources/` (или `site-packages/wiki_search/resources/`) можно удалить.
- `result["title"]` теперь заголовок статьи после редиректов (раньше — заголовок из дампа).
- `...` в summary добавляется только при реальной обрезке.
- Зависимости `wikipedia-api` и `regex` убраны, добавлены `platformdirs` и `filelock`.

## 📝 Лицензия
Распространяется по лицензии **[PolyForm Noncommercial](LICENSE.md)**.

Тексты Википедии в summary доступны по лицензии [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/); при показе указывайте источник (например, ссылку `result.url`).

Проект использует компоненты с открытым исходным кодом. Сведения о лицензиях см. в **[pyproject.toml](pyproject.toml)** и на официальных ресурсах зависимостей.
