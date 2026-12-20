import pytest


def test_inflected_query(finder):
    assert finder.find("Великого шелкового пути")[0] == "Великий шёлковый путь"
    assert finder.find("чёрных дыр")[0] == "Чёрная дыра"
    assert finder.find("теории относительности")[0] == "Теория относительности"


def test_yo_ye_insensitive(finder):
    assert "Шёлковый путь" in finder.find("шелковый путь")
    assert finder.find("елка")[0] in {"Ёлка", "Ель"}


def test_short_word_does_not_zero_the_strict_query(finder):
    # Раньше слово «и» обнуляло AND-запрос и всё уходило в нестрогий OR (находилась и просто «Москва»).
    cands = finder.candidates("Москва и Санкт-Петербург")
    assert [t for t, _ in cands.rows] == ["Москва — Санкт-Петербург"]


def test_titles_shorter_than_three_chars(finder):
    assert finder.find("ИИ") == ["ИИ"]
    assert sorted(finder.find("ра")) == ["РА", "Ра"]   # обе записи, регистр различается
    assert finder.find("ии в рф")[0] == "ИИ в РФ"       # все слова короткие -> фраза целиком
    assert finder.find("Wi-Fi")[0] == "Wi-Fi"           # «wi» и «fi» короче 3 символов


def test_latin_titles(finder):
    assert finder.find("Python")[0] == "Python"
    assert finder.find("skype")[0] == "Скайп (Skype)"
    assert finder.find("iphone")[0] == "iPhone"


def test_case_twins_are_both_kept(finder):
    assert finder.has_title("МИР") and finder.has_title("Мир")
    assert {"Мир", "МИР"} <= set(finder.find("мир", 5))


def test_exact_match_beats_bracketed(finder):
    assert finder.find("Москва")[0] == "Москва"
    assert finder.find("Волга")[0] == "Волга"


def test_has_title(finder):
    assert finder.has_title("великий шелковый путь") and finder.has_title("ии") and finder.has_title("Wi-Fi")
    # регрессия: ё в заголовке + словоформа не в начальной форме + знаки препинания
    assert finder.has_title("Чёрная дыра") and finder.has_title("чёрное море") and finder.has_title("черная дыра")
    assert finder.has_title("Достоевский, Фёдор Михайлович") and finder.has_title("достоевский, федор михайлович")
    assert not finder.has_title("Чёрная") and not finder.has_title("!!!")
    assert not finder.has_title("Несуществующая статья") and not finder.has_title("Яя")


@pytest.mark.parametrize("q", ["", "   ", "!!!", "\"", "'; DROP TABLE titles_fts;--", '"Мир"', "мир AND OR NOT", "*", "(("])
def test_weird_queries_do_not_crash(finder, q):
    assert isinstance(finder.find(q), list)


def test_empty_queries_return_nothing(finder):
    assert finder.find("") == [] and finder.find("!!!") == []


def test_info(finder):
    info = finder.info()
    assert info["schema_version"] == "2" and int(info["row_count"]) > 20
    assert info["dump_last_modified"] and info["built_at"]


def test_index_opened_read_only(finder):
    import sqlite3
    with pytest.raises(sqlite3.OperationalError):
        finder._conn.execute("DELETE FROM meta")


# -- регрессии по реальному разбору ошибок (служебные слова, дефисы, омонимия лемм) -------------

@pytest.mark.parametrize("query,expected", [
    ("из Нижнего Новгорода", "Нижний Новгород"),                   # раньше: «Вузы Нижнего Новгорода»
    ("на Байкале", "Байкал"),                                      # раньше: «Байкалеин»
    ("около Эльбруса", "Эльбрус"),                                 # раньше: «Автокод Эльбрус»
    ("о Великой Отечественной войне", "Великая Отечественная война"),   # раньше: «Орден…»
    ("Нью Йорк", "Нью-Йорк"),                                      # раньше: «Нью Йоркер»
])
def test_function_words_and_hyphens_do_not_hurt_ranking(finder, query, expected):
    assert finder.find(query, 3)[0] == expected


def test_all_lemma_variants_recover_homonymous_forms(finder):
    # «Юлия» — и имя «Юлия», и родительный падеж от «Юлий»; раньше AND по лемме «юлия» терял «Гай Юлий Цезарь»
    titles = [t for t, _ in finder.candidates("Юлия Цезаря").rows]
    assert "Гай Юлий Цезарь" in titles


def test_bracket_qualifier_typed_by_user_is_exact_match(finder):
    assert finder.find("Волга значения")[0] == "Волга (значения)"


@pytest.mark.parametrize("query,expected", [          # регрессия: служебное слово ТОЛЬКО в заголовке не должно быть бесплатным
    ("Москве", "Москва"),                              # не «В Москве»
    ("футбола", "Футбол"),                             # не «Около футбола»
    ("Украины", "Украина"),                            # не «С Украины»
    ("Млечного пути", "Млечный Путь"),                 # не «По Млечному Пути»
    ("Чёрного моря", "Чёрное море"),                   # не «У Чёрного моря»
    ("Ромео и Джульетта", "Ромео и Джульетта"),        # не «Ромео + Джульетта»
])
def test_function_word_only_in_title_is_not_free(finder, query, expected):
    assert finder.find(query, 3)[0] == expected


def test_significant_symbols_are_not_ignored(finder):
    # «Футбол+» — другой заголовок, он не должен считаться точным совпадением с «футбол»
    assert finder.find("футбол", 3)[0] == "Футбол"
    # язык «C++» против «C»: плюсы значимы, а дефисы по-прежнему нет
    assert finder.find("C++", 3)[0] == "C++"
    assert finder.find("нью йорк", 3)[0] == "Нью-Йорк"
