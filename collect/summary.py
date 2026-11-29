"""Сводка по собранным данным.

Считает строки, компании и разные формулировки — всего и в срезе первой части кейса,
показывает разбиение 60/40, категории и вклад каждого источника.

Запуск из корня проекта:

    python collect/summary.py

Сводка печатается на экран и сохраняется в data/summary.md.
"""
import json
from collections import Counter
from pathlib import Path

from categories import SLICE_CATEGORIES

RECORDS_FILE = Path("data/raw_services.jsonl")
SUMMARY_FILE = Path("data/summary.md")


def read_records():
    records = []
    with open(RECORDS_FILE, encoding="utf-8") as f:
        for line in f:
            records.append(json.loads(line))
    return records


def count_names(records):
    """Сколько разных формулировок: регистр и лишние пробелы не учитываются."""
    names = set()
    for record in records:
        names.add(" ".join(record["raw_name"].lower().split()))
    return len(names)


def count_companies(records):
    return len({record["company"] for record in records})


def main():
    records = read_records()
    in_slice = [record for record in records if record["category"] in SLICE_CATEGORIES]
    dates = sorted({record["fetched_at"][:10] for record in records})

    lines = []
    lines.append("# Сводка по сбору")
    lines.append("")
    lines.append("Категория: обслуживание и ремонт легковых автомобилей. Страницы скачаны: " + ", ".join(dates) + ".")
    lines.append("Срез первой части: " + " плюс ".join("«" + name + "»" for name in SLICE_CATEGORIES)
                 + ". Категории назначены правилами по словам, это черновая оценка.")
    lines.append("")
    lines.append("| | Всего | В срезе |")
    lines.append("|---|---|---|")
    lines.append("| Записей | " + str(len(records)) + " | " + str(len(in_slice)) + " |")
    lines.append("| Компаний | " + str(count_companies(records)) + " | " + str(count_companies(in_slice)) + " |")
    lines.append("| Разных формулировок | " + str(count_names(records)) + " | " + str(count_names(in_slice)) + " |")
    lines.append("")
    lines.append("Цель условия для первой части: 300–500 названий от 20–30 компаний;"
                 " минимум 200 строк от 15 компаний.")
    lines.append("")

    lines.append("## Разбиение 60/40")
    lines.append("")
    lines.append("| Часть | Компаний | Записей | В срезе |")
    lines.append("|---|---|---|---|")
    for part, title in (("research", "исследовательская"), ("control", "контрольная")):
        part_records = [record for record in records if record["split"] == part]
        part_slice = [record for record in in_slice if record["split"] == part]
        lines.append("| " + title + " | " + str(count_companies(part_records)) + " | "
                     + str(len(part_records)) + " | " + str(len(part_slice)) + " |")
    duplicates = [record for record in records if record["dup_in_research"]]
    duplicates_in_slice = [record for record in in_slice if record["dup_in_research"]]
    lines.append("")
    lines.append("Записей контрольной части, чьё название слово в слово есть в исследовательской: "
                 + str(len(duplicates)) + ", из них в срезе " + str(len(duplicates_in_slice))
                 + ". Они помечены полем `dup_in_research`.")
    lines.append("")

    lines.append("## Категории")
    lines.append("")
    lines.append("| Категория | Записей | Разных формулировок |")
    lines.append("|---|---|---|")
    by_category = Counter(record["category"] for record in records)
    for category, count in by_category.most_common():
        names = count_names([record for record in records if record["category"] == category])
        lines.append("| " + category + " | " + str(count) + " | " + str(names) + " |")
    lines.append("")

    lines.append("## Источники")
    lines.append("")
    lines.append("| Источник | Компания | Город | Часть | Записей | В срезе |")
    lines.append("|---|---|---|---|---|---|")
    total_by_source = Counter(record["source_id"] for record in records)
    slice_by_source = Counter(record["source_id"] for record in in_slice)
    shown = set()
    for record in records:
        source_id = record["source_id"]
        if source_id in shown:
            continue
        shown.add(source_id)
        lines.append("| " + source_id + " | " + record["company"] + " | " + record["city"] + " | "
                     + record["split"] + " | " + str(total_by_source[source_id]) + " | "
                     + str(slice_by_source[source_id]) + " |")

    text = "\n".join(lines) + "\n"
    SUMMARY_FILE.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
