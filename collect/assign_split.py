"""Разбиение источников на исследовательскую и контрольную части, примерно 60/40.

Условие кейса требует сделать разбиение до настройки правил: правила нормализации настраиваются
только на исследовательской части (research), а качество один раз считается на контрольной (control).

Запуск из корня проекта:

    python collect/assign_split.py

Правила:
- делим компании, а не страницы: все источники одной компании попадают в одну часть;
- пилотные источники идут в исследовательскую часть, потому что их уже изучали вручную;
- остальные компании упорядочиваются по хешу названия. Порядок получается случайным на вид,
  но при каждом запуске одним и тем же;
- уже назначенная часть не меняется: новые компании добавляются к имеющемуся разбиению.
"""
import csv
import hashlib
from pathlib import Path

SOURCES_FILE = Path("data/sources.csv")
RESEARCH_SHARE = 0.6


def main():
    with open(SOURCES_FILE, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        rows = list(reader)

    active = [row for row in rows if row["status"] != "rejected"]

    # Часть, уже известная для компании: назначенная раньше или «пилот».
    part_of = {}
    for row in active:
        if row["split"]:
            part_of[row["company"]] = row["split"]
    for row in active:
        if row["status"] == "pilot" and row["company"] not in part_of:
            part_of[row["company"]] = "research"

    companies = sorted({row["company"] for row in active})
    target = round(RESEARCH_SHARE * len(companies))
    research_now = sum(1 for company in companies if part_of.get(company) == "research")

    unassigned = [company for company in companies if company not in part_of]
    unassigned.sort(key=lambda company: hashlib.sha1(company.encode("utf-8")).hexdigest())
    for company in unassigned:
        if research_now < target:
            part_of[company] = "research"
            research_now += 1
        else:
            part_of[company] = "control"

    for row in active:
        row["split"] = part_of[row["company"]]

    with open(SOURCES_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    research = [company for company in companies if part_of[company] == "research"]
    control = [company for company in companies if part_of[company] == "control"]
    print("компаний:", len(companies))
    print("исследовательская часть:", len(research), "-", round(100 * len(research) / len(companies)), "%")
    print("контрольная часть:", len(control), "-", round(100 * len(control) / len(companies)), "%")
    print("новых назначений:", len(unassigned))


if __name__ == "__main__":
    main()
