"""
Живая проверка на проблемных запросах: что реально возвращает search() и есть ли среди ответов
страницы значений. Заодно это первая проверка REST-клиента на настоящей Википедии.

    python check_live.py --email you@example.com
    python check_live.py --email you@example.com "Ленина" "Нью Йорк"      # свои запросы
"""
import argparse

from wiki_search import WikiApiError, WikiSearcher

QUERIES = [
    "Льва Толстого", "Ленина", "Французской революции", "Сергей Королёв", "Эйфелевой башни",
    "о Великой Отечественной войне", "Нью Йорк", "на Байкале", "из Нижнего Новгорода",
    "около Эльбруса", "Пушкин поэт", "Юлия Цезаря",
]


def fmt(result):
    if result is None:
        return "None"
    return f"{result.title!r}" + ("  [СТРАНИЦА ЗНАЧЕНИЙ]" if result.is_disambiguation else "")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--email", required=True)
    ap.add_argument("--data-dir")
    ap.add_argument("queries", nargs="*")
    args = ap.parse_args()
    kw = dict(data_dir=args.data_dir, show_progress=False)

    with WikiSearcher(args.email, **kw) as plain, \
            WikiSearcher(args.email, skip_disambiguation=True, **kw) as skip:
        for query in args.queries or QUERIES:
            try:
                a, b = plain.search(query), skip.search(query)
            except WikiApiError as e:
                print(f"{query!r}\n    ОШИБКА API: {e}\n")
                continue
            differs = "" if (a and b and a.title == b.title) else "   <-- отличается"
            print(f"{query!r}")
            print(f"    по умолчанию:        {fmt(a)}   (совпало в индексе: {a.matched_title!r})" if a else "    по умолчанию:        None")
            print(f"    skip_disambiguation: {fmt(b)}{differs}\n")


if __name__ == "__main__":
    main()
