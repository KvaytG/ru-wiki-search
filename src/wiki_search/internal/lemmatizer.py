#
# lemmatizer.py — обёртка над pymorphy3 с ленивой инициализацией и ограниченным кэшем
#
from __future__ import annotations

import re
from functools import lru_cache

from .text import split_words

_CYRILLIC = re.compile(r"[а-яё]")


class Lemmatizer:
    def __init__(self, cache_size: int = 200_000):
        self._morph = None
        self._lemma = lru_cache(maxsize=cache_size)(self._lemma_uncached)
        self._variants = lru_cache(maxsize=cache_size)(self._variants_uncached)

    def _lemma_uncached(self, word: str) -> str:
        # Латиница, цифры и т.п. не склоняются — pymorphy для них только тратит время.
        if not _CYRILLIC.search(word):
            return word
        if self._morph is None:
            import pymorphy3
            self._morph = pymorphy3.MorphAnalyzer()
        return self._morph.parse(word)[0].normal_form.replace("ё", "е")

    def _variants_uncached(self, word: str) -> tuple[str, ...]:
        if not _CYRILLIC.search(word):
            return (word,)
        if self._morph is None:
            import pymorphy3
            self._morph = pymorphy3.MorphAnalyzer()
        forms: list[str] = []
        for i, parse in enumerate(self._morph.parse(word)[:4]):
            if i and parse.score < 0.05:   # первый разбор берём всегда, остальные — если правдоподобны
                break
            form = parse.normal_form.replace("ё", "е")
            if form not in forms:
                forms.append(form)
        return tuple(forms)

    def lemma_variants(self, word: str) -> tuple[str, ...]:
        """
        Леммы всех правдоподобных разборов слова; первая совпадает с ``lemma(word)``.
        «юлия» -> («юлия», «юлий»): форма может быть и именем «Юлия», и родительным от «Юлий».
        Используется только для запроса, чтобы не терять статьи из-за омонимии; в индексе
        по-прежнему хранится лемма первого разбора.
        """
        return self._variants(word)

    def lemma(self, word: str) -> str:
        """Лемма слова (слово должно быть нормализовано: нижний регистр, ё→е)."""
        return self._lemma(word)

    def lemmatize_text(self, text: str) -> str:
        """Леммы всех слов текста через пробел."""
        return " ".join(self._lemma(w) for w in split_words(text))
