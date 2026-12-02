"""

Применение нормализации к корпусу

Что делает:
Читает data/raw_services.jsonl и пишет:
    data/normalized_services.jsonl  - корпус: name_norm, norm_status, признаки, журнал правил
    data/normalization_report.md    - сводка: уникальные формулировки, склейки, правила, замеры
    logs/norm_review.jsonl          - записи needs_review для ручного разбора

Запуск из корня проекта:
    python normalize/normalize.py             # полный прогон
    python normalize/normalize.py --suggest   # кандидаты в словарь, только research-часть

К сайтам не обращается, результат детерминирован: повторный запуск даёт те же файлы
Поля raw_* и group_id не изменяются: group_id заполняет роль 3

"""


import argparse
import json
import re
import time
import tracemalloc
from collections import Counter, defaultdict
from pathlib import Path

from text_norm import ACTIONS, load_dictionaries, normalize_name

ROOT = Path(__file__).resolve().parents[1]
IN_FILE = ROOT / "data" / "raw_services.jsonl"
OUT_FILE = ROOT / "data" / "normalized_services.jsonl"
REPORT_FILE = ROOT / "data" / "normalization_report.md"
REVIEW_FILE = ROOT / "logs" / "norm_review.jsonl"
SUGGEST_FILE = ROOT / "data" / "norm_suggestions.md"
SLICE = {"ТО и расходники", "тормозная система"}   # Это срез первой части как в data/summary.md
STOP = {"в", "на", "с", "со", "без", "и", "или", "за", "по", "от", "до", "шт", "ось", "оси", "пара", "комплект"}


def read_records(path=IN_FILE):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def normalize_record(rec, dicts):
    """Копия записи с заполнеными полями нормализации. Исходные поля не трогаем"""
    out = dict(rec)
    out.update(normalize_name(rec["raw_name"], rec.get("section_path") or [], dicts))
    return out


def clean_raw(s):
    """Метрика дашборда: уникальные raw_name после уборки пробелов и регистра"""
    return " ".join(s.lower().split())


def bench(records, dicts):
    """Время и пик памяти на вложенных выборках"""
    rows = []
    for n in sorted({min(x, len(records)) for x in (250, 500, 1000, len(records))}):
        tracemalloc.start()
        t0 = time.perf_counter()
        for r in records[:n]:
            normalize_record(r, dicts)
        dt = time.perf_counter() - t0
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        rows.append((n, round(dt, 3), round(peak / 1e6, 1)))
    return rows


def make_report(raw, norm, dicts, bench_rows):
    def stats(rows):
        return (len(rows), len({r["raw_name"] for r in rows}),
                len({clean_raw(r["raw_name"]) for r in rows}), len({r["name_norm"] for r in rows}))

    total, sl = stats(norm), stats([r for r in norm if r["category"] in SLICE])
    review = [r for r in norm if r["norm_status"] == "needs_review"]
    rules = Counter(rule.split(":")[0] for r in norm for rule in r["norm_rules"])
    groups = defaultdict(list)
    for r in norm:
        groups[r["name_norm"]].append(r)
    merges = sorted(((k, v) for k, v in groups.items() if len({x["raw_name"] for x in v}) > 1),
                    key=lambda kv: len({x["raw_name"] for x in kv[1]}), reverse=True)
    date = max((r.get("fetched_at", "") for r in raw), default="")[:10]

    slice_names = "», «".join(sorted(SLICE))
    L = ["# Сводка по нормализации", "",
         f"Данные от {date}. Словари составлены по исследовательской части. контрольная при настройке не использовалась",
         f"Срез первой части: категории «{slice_names}»", "",
         "| | Записей | Уникальных raw (точно) | Уникальных raw (регистр+пробелы) | Уникальных name_norm |",
         "|---|---|---|---|---|",
         f"| Всего | {total[0]} | {total[1]} | {total[2]} | {total[3]} |",
         f"| В срезе | {sl[0]} | {sl[1]} | {sl[2]} | {sl[3]} |", "",
         "Требование первой части: не меньше 100 разных формулировок после нормализации в срезе", "",
         "## Разбиение 60/40", "",
         "| Часть | Записей | Уникальных name_norm | Needs review |", "|---|---|---|---|"]
    for part in ("research", "control"):
        rows = [r for r in norm if r["split"] == part]
        nr = sum(1 for r in rows if r["norm_status"] == "needs_review")
        L.append(f"| {part} | {len(rows)} | {len({r['name_norm'] for r in rows})} | {nr} |")
    L += ["", f"## Ручная проверка: {len(review)} записей ({len(review)/max(len(norm),1):.1%})", "",
          "Полный список — в logs/norm_review.jsonl. Причины: одиночные названия без объекта, "
          "нераскрытые сокращения, несколько действий в строке, достройка разделом без табличного правила", "",
          "## Сработавшие правила", "", "| Правило | Применений |", "|---|---|"]
    L += [f"| {k} | {v} |" for k, v in rules.most_common()]
    L += ["", "## Примеры склеек (разные raw -> один name_norm)", ""]
    for k, v in merges[:10]:
        variants = sorted({x["raw_name"] for x in v})
        L.append(f"- **{k}** <- " + " | ".join(variants[:4]) + (" | ..." if len(variants) > 4 else ""))
    L += ["", "## Словари", "",
          f"Сокращения: {len(dicts['abbreviations'])}, опечатки: {len(dicts['typos'])}, "
          f"синонимы: {len(dicts['synonyms'])} канонических форм, "
          f"достройки по разделу: {len(dicts['context_completions'])}, марки: {len(dicts['car_brands'])}", "",
          "## Замеры (вложенные выборки)", "",
          "| Записей | Время, с | Пик памяти, МБ |", "|---|---|---|"]
    L += [f"| {n} | {t} | {m} |" for n, t, m in bench_rows]
    L += ["", "## Ограничения", "",
          "- name_norm — форма для сопоставления, не для показа; падежи не лемматизируются,",
          "  частые словоформы сводятся словарём вручную (расширение через --suggest)",
          "- «замена» и «снятие установка» намеренно не объединяются: разный состав работ",
          "- Признаки (состав, количество, марка) скопированы в norm_features, но из текста не удалены",
          "- Группировку (group_id) и пары для разметки делает роль 3 по name_norm"]
    return "\n".join(L) + "\n"


def suggest(raw, dicts):
    """Кандидаты на пополнение словарей. Только split=research, чтобы не подглядывать в контроль"""
    rows = [r for r in raw if r["split"] == "research"]
    frag, unknown, tokens = Counter(), Counter(), Counter()
    for r in rows:
        res = normalize_name(r["raw_name"], r.get("section_path") or [], dicts)
        toks = res["name_norm"].split()
        if not any(t in ACTIONS for t in toks) or res["norm_status"] == "needs_review":
            frag[(r["raw_name"], " > ".join(r.get("section_path") or []))] += 1
        unknown.update(re.findall(r"\b[а-я]{1,6}\.(?=\s|$)", res["name_norm"]))
        tokens.update(t for t in toks if t not in STOP and t not in ACTIONS and not t.isdigit())
    L = ["# Кандидаты в словари (только research)", "",
         "## Названия без действия / на проверку (кандидаты в context_completions)", ""]
    L += [f"- {n!r} | раздел: {s} | {c} шт." for (n, s), c in frag.most_common(40)]
    L += ["", "## Нераскрытые сокращения (кандидаты в abbreviations)", ""]
    L += [f"- {k} | {v}" for k, v in unknown.most_common(30)] or ["(нет)"]
    L += ["", "## Частые слова для просмотра (кандидаты в синонимы/словоформы)", ""]
    L += [f"{k}: {v}" for k, v in tokens.most_common(60)]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--suggest", action="store_true", help="кандидаты в словарь по research-части")
    args = ap.parse_args()
    dicts = load_dictionaries()
    raw = read_records()
    if args.suggest:
        SUGGEST_FILE.write_text(suggest(raw, dicts), encoding="utf-8")
        print("кандидаты ->", SUGGEST_FILE)
        return
    norm = [normalize_record(r, dicts) for r in raw]
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        for r in norm:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    REVIEW_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(REVIEW_FILE, "w", encoding="utf-8") as f:
        for r in norm:
            if r["norm_status"] == "needs_review":
                f.write(json.dumps({k: r[k] for k in ("record_id", "source_id", "raw_name",
                                                      "section_path", "name_norm", "norm_rules")},
                                   ensure_ascii=False) + "\n")
    REPORT_FILE.write_text(make_report(raw, norm, dicts, bench(raw, dicts)), encoding="utf-8")
    nr = sum(1 for r in norm if r["norm_status"] == "needs_review")
    print(f"записей: {len(norm)}, уникальных name_norm: {len({r['name_norm'] for r in norm})}, "
          f"needs_review: {nr}")
    print("->", OUT_FILE, "|", REPORT_FILE, "|", REVIEW_FILE)


if __name__ == "__main__":
    main()