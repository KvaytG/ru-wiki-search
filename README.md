
# ru-wiki-search

![US](https://kvaytg.ru/common/flags/us-21x16.svg) **English** | [![RU](https://kvaytg.ru/common/flags/ru-21x16.svg) Русский](README.ru.md)

![Python 3.10](https://img.shields.io/badge/Python-3.10-blue) ![PolyForm License](https://img.shields.io/badge/License-PolyForm-blue) [![Sponsor](https://img.shields.io/badge/Sponsor-%E2%9D%A4-red)](https://kvaytg.ru/donate.php?lang=en)

A lightweight library for high-speed local searching through Russian Wikipedia titles, featuring fuzzy matching and automatic summary extraction.

## 📚 Usage
```python
from wiki_search import WikiSearcher

with WikiSearcher('your-email@example.com') as searcher:
    result = searcher.search('Великого шелкового пути')

    if result:
        print(f'Title: {result.title}')      # Великий шёлковый путь
        print(f'URL: {result.url}')          # https://ru.wikipedia.org/wiki/Великий_шёлковый_путь
        print(f'Summary: {result.summary}')  # Великий шёлковый путь — караванная дорога, связывавшая Восточную Азию...
```

More than one answer, or titles only:
```python
searcher.search_many('Пушкин', limit=5)   # up to 5 different articles (redirects to one article are merged)
searcher.suggest('Пушкин', limit=5)       # best titles from the local index, no network requests
```

`SearchResult` fields: `title` (article title after redirects), `url`, `summary`, `matched_title` (what matched in the local index), `description` (short Wikidata description) and `is_disambiguation`. Dict-style access (`result["title"]`) still works.

`search()` tries the next candidate if the best title no longer exists. With `skip_disambiguation=True` it also skips disambiguation pages in favour of the next candidate (a disambiguation page is returned only if nothing else fits). "Not found" gives `None`; network failures raise `WikiApiError`.

Options: `WikiSearcher(email=None, *, user_agent=None, data_dir=None, ranking=None, summary_sentences=2, max_summary_chars=None, fallback_candidates=5, skip_disambiguation=False, session=None, load_index=True, ...)`.
Pass `user_agent="MyApp/1.0 (contact@example.com)"` instead of an e-mail if you prefer.

## 💾 First run and index storage
On first start the library downloads the Wikipedia titles dump and builds a local SQLite index. **This takes a while** (every title is lemmatized), so the constructor blocks; pass `load_index=False` and call `searcher.load()` later if that is a problem. It happens once.

- The index lives in the user cache directory (`~/.cache/ru-wiki-search` on Linux), not inside the package. Override with `data_dir=...` or the `RU_WIKI_SEARCH_DATA_DIR` environment variable.
- The build is atomic: an interrupted build (Ctrl+C, crash, no network) leaves no broken index, and the next start continues from the downloaded archive. Parallel processes are serialized with a file lock.
- Titles in Cyrillic and Latin letters, digits and punctuation are indexed (e.g. `Python`, `Wi-Fi`). Titles with other scripts are skipped.
- `searcher.index_info()` returns the dump date and size. The index is **not** updated automatically; delete the data directory to rebuild it from the latest dump.

## 🎯 Tuning ranking weights (NDCG)
Titles are ranked by a formula with a few weights (`RankingConfig`). You can fit them to your own queries:

```bash
pip install "ru-wiki-search[tune]"
python -m wiki_search.tuning --benchmark benchmarks/seed.jsonl --k 5 --trials 300 --output ranking.json
```
```python
from wiki_search import WikiSearcher, RankingConfig
searcher = WikiSearcher('your-email@example.com', ranking=RankingConfig.load('ranking.json'))
```
The benchmark is a JSONL file: `{"query": "москве", "relevant": {"Москва": 3, "Москва (значения)": 1}}` (graded relevance, higher is better). The tool maximizes NDCG@k on a training part of the benchmark (Optuna), reports NDCG and Hit@1 on a held-out part, warns about expected titles missing from the index, and saves the weights only if the held-out score did not get worse (`--force` overrides). `benchmarks/seed.jsonl` (42 queries) and `benchmarks/generated.jsonl` (152 queries, grouped by case: inflections, name order, homonyms, short words, hyphens, Latin, ё) were written from memory by a language model without access to the index. Pass several files at once (`--benchmark benchmarks/seed.jsonl benchmarks/generated.jsonl`, no need to concatenate them) and first clean them with `--write-pruned benchmarks/all.pruned.jsonl` (drops titles missing from your index; review the printed list). The index also contains redirects (`Альберт Эйнштейн` → `Эйнштейн, Альберт`), and `search()` resolves them through the API, so any redirect to the right article is a correct answer. Run `python -m wiki_search.tuning --benchmark FILE --email you@example.com --expand-aliases OUT.jsonl` once (needs internet) to add an `aliases` field: the metric then counts an article once, whichever of its titles ranks first. Without it, redirects to the right article are scored as misses. The files are cleaner than real queries, so extend them with real ones before trusting the result. Defaults are unchanged until you tune them.

## 📥 Installation
```bash
pip install git+https://github.com/KvaytG/ru-wiki-search.git
```

## ⬆️ Upgrading from 1.2
- The index moved out of the package directory and its format changed, so it is rebuilt once. The old `src/wiki_search/resources/` (or `site-packages/wiki_search/resources/`) can be deleted.
- `result["title"]` is now the article title after redirects (before: the title from the dump).
- Summaries get `...` only when they were actually truncated.
- Dependencies `wikipedia-api` and `regex` are gone; `platformdirs` and `filelock` were added.

## 📝 License
Licensed under the **[PolyForm Noncommercial](LICENSE.md)** license.

Wikipedia text returned in summaries is available under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/); attribute it (e.g. link `result.url`) when you show it.

This project uses open-source components. For license details see **[pyproject.toml](pyproject.toml)** and dependencies' official websites.
