import json
from collections import Counter
from pathlib import Path

RECORDS_FILE = Path("data/raw_services.jsonl")

# Черновой список для оценки среза «ТО и расходники плюс тормозная система».
# Окончательный список объектов согласуется с командой.
SLICE_STEMS = [
    "масл", "фильтр", "свеч", "ремн", "ремен", "антифриз", "охлажда", "жидкост",
    "тормоз", "колодк", "суппорт", "барабан", "abs", "ручн", "стояночн",
]

records = []
with open(RECORDS_FILE, encoding="utf-8") as f:
    for line in f:
        records.append(json.loads(line))

by_source = Counter()
for record in records:
    by_source[record["source_id"]] += 1

print("всего записей:", len(records))
print("компаний:", len(by_source))
for source_id, count in by_source.items():
    print(" ", source_id, count)

slice_by_source = Counter()
for record in records:
    name = record["raw_name"].lower()
    for stem in SLICE_STEMS:
        if stem in name:
            slice_by_source[record["source_id"]] += 1
            break

print("в срезе, черновая оценка:", sum(slice_by_source.values()))
for source_id, count in slice_by_source.items():
    print(" ", source_id, count)
