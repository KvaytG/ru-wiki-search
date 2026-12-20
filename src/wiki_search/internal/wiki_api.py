#
# wiki_api.py — получение краткого описания статьи через REST API Википедии
#
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote

import requests

from .http import DEFAULT_TIMEOUT

SUMMARY_URL = "https://ru.wikipedia.org/api/rest_v1/page/summary/{title}"
ARTICLE_URL = "https://ru.wikipedia.org/wiki/{title}"
ACTION_API_URL = "https://ru.wikipedia.org/w/api.php"


class WikiApiError(RuntimeError):
    """Сетевая ошибка или неожиданный ответ API (но не «страница не найдена»)."""


@dataclass(frozen=True)
class PageSummary:
    title: str                 # заголовок статьи после разрешения редиректов
    url: str
    extract: str               # вводный текст статьи (может быть пустым)
    description: str | None    # короткое описание из Викиданных
    is_disambiguation: bool    # страница значений


class WikiClient:
    """Один HTTP-запрос на статью: текст, канонический URL, редиректы и тип страницы."""

    def __init__(self, session: requests.Session, timeout=DEFAULT_TIMEOUT, url_template: str = SUMMARY_URL):
        self._session = session
        self._timeout = timeout
        self._url_template = url_template

    def get_summary(self, title: str) -> PageSummary | None:
        """:return: PageSummary либо None, если страницы с таким заголовком нет."""
        url = self._url_template.format(title=quote(title.replace(" ", "_"), safe=""))
        try:
            # Редиректы Википедии (302 на целевую статью) requests проходит сам.
            response = self._session.get(
                url, timeout=self._timeout, headers={"Accept": "application/json"}
            )
        except requests.RequestException as e:
            raise WikiApiError(f"Request failed for '{title}': {e}") from e

        if response.status_code == 404:
            return None
        try:
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as e:
            raise WikiApiError(f"Unexpected response for '{title}': {e}") from e

        kind = str(data.get("type", ""))
        if "not_found" in kind:
            return None

        titles = data.get("titles") or {}
        page_title = (
            titles.get("normalized")
            or data.get("title")
            or str(titles.get("canonical", title)).replace("_", " ")
        )
        page_url = ((data.get("content_urls") or {}).get("desktop") or {}).get("page") or \
            ARTICLE_URL.format(title=quote(page_title.replace(" ", "_"), safe=":/()_,!*'~-."))
        return PageSummary(
            title=page_title,
            url=page_url,
            extract=data.get("extract") or "",
            description=data.get("description"),
            is_disambiguation=(kind == "disambiguation"),
        )


def get_redirects(
    session: requests.Session,
    title: str,
    *,
    timeout=DEFAULT_TIMEOUT,
    max_aliases: int = 3000,
    url: str = ACTION_API_URL,
) -> tuple[str | None, list[str]]:
    """
    Статья и все заголовки-редиректы, которые на неё ведут (только основное пространство имён).

    Если ``title`` сам редирект, он разрешается до целевой статьи. Используется при подготовке
    бенчмарка: пользователю нужна статья, а не конкретная строка заголовка.

    :return: (заголовок статьи, редиректы); (None, []), если страницы нет.
    """
    params: dict[str, str] = {
        "action": "query", "format": "json", "formatversion": "2", "prop": "redirects",
        "titles": title, "redirects": "1", "rdlimit": "max", "rdnamespace": "0",
    }
    canonical: str | None = None
    aliases: list[str] = []
    while True:
        try:
            response = session.get(url, params=params, timeout=timeout)
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as e:
            raise WikiApiError(f"Request failed for '{title}': {e}") from e
        if "error" in data:
            raise WikiApiError(f"API error for '{title}': {data['error']}")
        pages = (data.get("query") or {}).get("pages") or []
        if not pages or pages[0].get("missing") or pages[0].get("invalid"):
            return None, []
        canonical = pages[0]["title"]
        aliases.extend(r["title"] for r in pages[0].get("redirects", []))
        cont = data.get("continue")
        if not cont or len(aliases) >= max_aliases:
            return canonical, aliases[:max_aliases]
        params.update(cont)
