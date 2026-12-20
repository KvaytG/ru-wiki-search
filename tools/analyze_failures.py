"""
Разбор ошибок поиска по бенчмарку: что не находится и что выдаётся вместо ожидаемого.

    python analyze_failures.py benchmarks\all.pruned.jsonl [--data-dir ПАПКА] [--out failures.txt]

Скрипт ничего не подбирает и не меняет. Запускайте из папки проекта (или после pip install -e .).
"""
import argparse
import sys

from wiki_search.internal import WikiTitleFinder
from wiki_search.tuning import accepted_keys, load_benchmarks, title_key


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("benchmark", nargs="+", help="один или несколько JSONL-файлов")
    ap.add_argument("--data-dir", help="каталог индекса (по умолчанию тот же, что у WikiSearcher)")
    ap.add_argument("--out", help="записать отчёт в файл (UTF-8) вместо вывода на экран")
    args = ap.parse_args()

    items = load_benchmarks(args.benchmark)
    missed, wrong, ok = [], [], 0
    with WikiTitleFinder(data_dir=args.data_dir) as finder:
        for item in items:
            cands = finder.candidates(item.query)
            relevant = accepted_keys(item)                         # статьи и их алиасы (редиректы)
            ranked = finder.rank(cands, 1000)                      # весь список кандидатов в порядке ранжирования
            positions = [i for i, t in enumerate(ranked, 1) if title_key(t) in relevant]
            if not positions:
                missed.append((item, len(cands.rows), ranked[:3]))
            elif positions[0] > 1:
                wrong.append((item, positions[0], ranked[:3]))
            else:
                ok += 1

    out = []
    total = len(items)
    if not any(item.aliases for item in items):
        out.append("ВНИМАНИЕ: в бенчмарке нет алиасов, поэтому редирект на верную статью считается ошибкой.\n"
                   "Добавьте их:  python -m wiki_search.tuning --benchmark FILE --email you@example.com --expand-aliases OUT.jsonl\n")
    out.append(f"Всего запросов: {total}; верно на 1-м месте: {ok} ({ok / total:.0%}); "
               f"ожидаемого нет среди кандидатов: {len(missed)}; есть, но не на 1-м месте: {len(wrong)}\n")

    out.append(f"=== А. Ожидаемого НЕТ среди кандидатов ({len(missed)}) ===")
    out.append("Веса тут бессильны: либо ошибка в разметке, либо поиск кандидатов не находит статью.\n")
    for item, n, top in missed:
        out.append(f"  {item.query!r}\n      ожидалось: {list(item.relevant)}\n      кандидатов: {n}; выдаётся: {top}")

    near = [w for w in wrong if w[1] <= 5]
    far = [w for w in wrong if w[1] > 5]
    out.append(f"\n=== Б. Ожидаемый в кандидатах на позициях 2–5 ({len(near)}) — вот это можно улучшить весами ===")
    for item, pos, top in sorted(near, key=lambda w: w[1]):
        out.append(f"  {item.query!r}  (ожидаемый на позиции {pos})\n      ожидалось: {list(item.relevant)}\n      выдаётся: {top}")

    out.append(f"\n=== В. Ожидаемый глубже 5-й позиции ({len(far)}) — весами исправить трудно ===")
    for item, pos, top in sorted(far, key=lambda w: w[1]):
        out.append(f"  {item.query!r}  (позиция {pos})\n      ожидалось: {list(item.relevant)}\n      выдаётся: {top}")

    text = "\n".join(out) + "\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"Отчёт записан в {args.out}\n" + out[0])
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
