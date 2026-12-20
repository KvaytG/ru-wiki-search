#
# scoring.py — признаки пары «запрос — заголовок» и их свёртка в скор
#
from __future__ import annotations

from dataclasses import dataclass

from rapidfuzz import fuzz

from .ranking import RankingConfig
from .text import prune_function_words, split_tokens


@dataclass(frozen=True, slots=True)
class Features:
    """Признаки, не зависящие от весов (их можно посчитать один раз и перебирать веса)."""
    sim_raw: float        # схожесть сырых строк, 0..1
    sim_lemma: float      # схожесть строк лемм, 0..1
    exact: bool           # строки совпали полностью
    exact_lemma: bool     # совпали леммы
    has_brackets: bool    # в заголовке есть скобка
    len_diff: int         # |len(запрос) - len(заголовок)|

    def as_row(self) -> tuple[float, float, float, float, float, float]:
        return (
            self.sim_raw, self.sim_lemma, float(self.exact),
            float(self.exact_lemma), float(self.has_brackets), float(self.len_diff),
        )


def _sim(a: str, b: str) -> float:
    return fuzz.token_sort_ratio(a, b) / 100.0


def extract_features(
    query_lower: str, query_lemmas: str, title: str, title_lemmas: str
) -> Features:
    """
    Слова сравниваются без регистра и большинства знаков препинания, с ё=е: «Нью Йорк» = «Нью-Йорк»,
    «Москва река» = «Москва (река)». Символы + # & @ % значимы: «Футбол+» не равен «Футбол». Служебные слова запроса, которых нет в заголовке, игнорируются
    («на Байкале» ~ «Байкал»), а служебные слова заголовка, которых нет в запросе, остаются и снижают
    схожесть («В Москве» хуже «Москвы» для запроса «Москве»).

    :param query_lower: ``query.strip().lower()``
    :param query_lemmas: леммы запроса через пробел
    """
    q_words, t_words = split_tokens(query_lower), split_tokens(title)
    ql_words, tl_words = query_lemmas.split(), title_lemmas.split()
    q_eff = prune_function_words(q_words, t_words)
    ql_eff = prune_function_words(ql_words, tl_words)

    sim_raw = _sim(" ".join(q_eff), " ".join(t_words))
    sim_lemma = _sim(" ".join(ql_eff), " ".join(tl_words)) if (ql_words and tl_words) else sim_raw
    return Features(
        sim_raw=sim_raw,
        sim_lemma=sim_lemma,
        exact=q_words == t_words,                      # все слова, включая служебные
        exact_lemma=bool(ql_words) and ql_eff == tl_words,
        has_brackets="(" in title,
        len_diff=abs(len(query_lower) - len(title.strip().lower())),
    )


def combine(f: Features, cfg: RankingConfig) -> float:
    """Итоговый скор: чем выше, тем лучше. Формула идентична прежней calculate_score."""
    sim = cfg.w_raw_ratio * f.sim_raw + (1.0 - cfg.w_raw_ratio) * f.sim_lemma
    score = sim * cfg.w_sim * (cfg.brackets_penalty if f.has_brackets else 1.0)
    if f.exact:
        score += cfg.exact_bonus
    elif f.exact_lemma:
        score += cfg.exact_bonus * cfg.exact_lemma_ratio
    return score - f.len_diff * cfg.w_len_penalty
