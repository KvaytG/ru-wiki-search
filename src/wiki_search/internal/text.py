#
# text.py — нормализация запросов и подготовка краткого описания
#
from __future__ import annotations

import re

_WORD_PATTERN = re.compile(r"\w+")
# Слова и значимые символы: «C++» ≠ «C», «Футбол+» ≠ «Футбол». Дефисы, запятые и т.п. значимыми не считаются.
_TOKEN_PATTERN = re.compile(r"\w+|[+#&@%$=*]")
_SPACES_PATTERN = re.compile(r"\s+")
_SPACE_BEFORE_PUNCT = re.compile(r"\s+([,;:.!?])")
_TRAILING_PUNCT = re.compile(r"[\s.!?…,;:—–-]+$")

# Знаки, которыми может заканчиваться предложение, закрывающие кавычки/скобки после них
# и пробелы. Группы: (знаки конца)(закрывающие)(пробелы).
_BOUNDARY = re.compile(r"([.!?…]+)([\"»”)\]]*)(\s+)")
_WORD_BEFORE = re.compile(r"(\w+)$")

# Сокращения (в нижнем регистре, без точки), после которых точка НЕ заканчивает предложение.
# Однобуквенные («в.», «г.», «н. э.», инициалы «А. С.») обрабатываются отдельно.
ABBREVIATIONS = frozenset({
    "гг", "вв", "др", "пр", "им", "ул", "пл", "просп", "пер", "обл", "кв", "корп", "стр",
    "рис", "табл", "тыс", "млн", "млрд", "трлн", "руб", "коп", "долл", "англ", "лат", "рус",
    "нем", "фр", "итал", "исп", "греч", "араб", "яп", "кит", "букв", "ср", "см", "напр",
    "прим", "проф", "акад", "доц", "чл", "корр", "канд", "докт", "ген", "св", "пос", "пгт",
    "оз", "тт", "вып", "изд", "ред", "сост", "авт", "сокр", "мин", "сек", "гос", "евр",
})


# Служебные слова (предлоги, союзы). Лишние в запросе («из Нижнего Новгорода» против «Нижний Новгород»)
# при сравнении игнорируются; см. prune_function_words.
FUNCTION_WORDS = frozenset({
    "в", "во", "на", "с", "со", "о", "об", "обо", "от", "ото", "из", "изо", "к", "ко", "по", "за",
    "над", "надо", "под", "подо", "при", "про", "для", "до", "у", "без", "безо", "около", "через",
    "между", "перед", "предо", "после", "среди", "вокруг", "против", "возле", "и", "а", "но", "или",
})


def normalize_text(text: str) -> str:
    """Нижний регистр и замена «ё» на «е» — так хранятся леммы и нормализуются слова запроса."""
    return text.lower().replace("ё", "е")


def split_words(text: str) -> list[str]:
    """Слова (буквы, цифры, подчёркивание) в нормализованном тексте."""
    return _WORD_PATTERN.findall(normalize_text(text))


def prune_function_words(words: list[str], reference: list[str]) -> list[str]:
    """
    Убирает из слов запроса служебные слова, которых нет в ``reference`` (заголовке).
    «из Нижнего Новгорода» → «Нижнего Новгорода» при сравнении с «Нижний Новгород», но слово
    остаётся, если оно есть и в заголовке («Горе от ума»). Асимметрия намеренна: служебное слово
    в заголовке, которого нет в запросе («В Москве» против «Москве»), — это отличие, а не мусор.
    Если после отбрасывания ничего не осталось, возвращаются все слова.
    """
    ref = set(reference)
    return [w for w in words if w not in FUNCTION_WORDS or w in ref] or words


def split_tokens(text: str) -> list[str]:
    """Как split_words, но значимые символы (+ # & @ % $ = *) остаются отдельными токенами."""
    return _TOKEN_PATTERN.findall(normalize_text(text))


def collapse_spaces(text: str) -> str:
    return _SPACES_PATTERN.sub(" ", text).strip()


# ---------------------------------------------------------------------------
# Скобки
# ---------------------------------------------------------------------------

def remove_parenthesized(text: str) -> str:
    """
    Удаляет содержимое круглых скобок вместе с предшествующим пробелом.
    Вложенные скобки обрабатываются; незакрытая «(» остаётся в тексте как есть.
    """
    pairs: list[tuple[int, int]] = []
    stack: list[int] = []
    for i, ch in enumerate(text):
        if ch == "(":
            stack.append(i)
        elif ch == ")" and stack:
            pairs.append((stack.pop(), i + 1))

    # Берём только внешние пары (пары вложены строго, поэтому достаточно одного прохода).
    pairs.sort(key=lambda p: (p[0], -p[1]))
    outer: list[tuple[int, int]] = []
    last_end = -1
    for start, end in pairs:
        if start >= last_end:
            outer.append((start, end))
            last_end = end

    if not outer:
        return text

    parts: list[str] = []
    pos = 0
    for start, end in outer:
        parts.append(text[pos:start].rstrip(" \t") if start > pos else "")
        pos = end
    parts.append(text[pos:])
    result = "".join(parts)
    # Если скобка была в начале текста или перед знаком препинания — подчищаем остатки пробелов.
    return _SPACE_BEFORE_PUNCT.sub(r"\1", result).strip()


# ---------------------------------------------------------------------------
# Предложения
# ---------------------------------------------------------------------------

def _ends_with_abbreviation(text: str, punct_start: int) -> bool:
    """Стоит ли перед точкой (text[punct_start]) сокращение или инициал."""
    m = _WORD_BEFORE.search(text[max(0, punct_start - 16):punct_start])
    if not m:
        return False
    word = m.group(1)
    if len(word) == 1 and word.isalpha():  # «в.», «г.», «н.», «э.», «А.»
        return True
    return word.lower() in ABBREVIATIONS


def split_sentences(text: str) -> list[str]:
    """
    Делит текст на предложения с учётом русских сокращений.

    Граница — это «.», «!», «?» или «…» с пробелом после, за которыми идёт не строчная буква,
    при этом точка после сокращения («в.», «г.», «н. э.», «им.», «тыс.», инициалы) границей
    не считается. Эвристика намеренно консервативна: в спорных случаях предложения
    склеиваются, а не рубятся посередине.
    """
    sentences: list[str] = []
    start = 0
    for m in _BOUNDARY.finditer(text):
        nxt = text[m.end():m.end() + 1]
        if not nxt or nxt.islower():
            continue
        if m.group(1) == "." and _ends_with_abbreviation(text, m.start(1)):
            continue
        sentence = text[start:m.end(2)].strip()
        if sentence:
            sentences.append(sentence)
        start = m.end()
    tail = text[start:].strip()
    if tail:
        sentences.append(tail)
    return sentences


# ---------------------------------------------------------------------------
# Краткое описание
# ---------------------------------------------------------------------------

def make_summary(
    text: str | None,
    max_sentences: int = 2,
    max_chars: int | None = None,
) -> str | None:
    """
    Готовит краткое описание из вводного абзаца статьи.

    - убирает содержимое скобок и знак ударения;
    - оставляет не более ``max_sentences`` предложений и (опционально) не более ``max_chars`` символов;
    - «...» добавляется только если текст действительно был обрезан.
    """
    if not text:
        return None
    text = collapse_spaces(remove_parenthesized(text).replace("\u0301", ""))
    if not text:
        return None

    max_sentences = max(1, max_sentences)
    parts = split_sentences(text)
    truncated = len(parts) > max_sentences
    summary = " ".join(parts[:max_sentences])

    if max_chars is not None and len(summary) > max_chars:
        cut = summary[:max_chars]
        if summary[max_chars] != " " and " " in cut:  # не режем слово пополам
            cut = cut.rsplit(" ", 1)[0]
        summary = cut
        truncated = True

    if truncated:
        summary = _TRAILING_PUNCT.sub("", summary) + "..."
    return summary
