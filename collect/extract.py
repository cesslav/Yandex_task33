"""Извлечение строк прайса из сохранённых страниц.

К сайтам программа не обращается: она читает только data/raw_html, реестр источников
и журнал загрузок. Результат каждый раз пишется заново, поэтому повторный запуск не даёт дублей.

Запуск из корня проекта:

    python collect/extract.py

Как устроена страница каждого сайта, описано в parsers.py. Здесь общий код: к строкам прайса
добавляются сведения об источнике, дата скачивания, постоянный номер записи и категория.
"""
import csv
import hashlib
import json
from pathlib import Path

from bs4 import BeautifulSoup

from categories import guess_category
from parsers import parse_page

RAW_DIR = Path("data/raw_html")
SOURCES_FILE = Path("data/sources.csv")
MANIFEST_FILE = Path("data/fetch_manifest.jsonl")
OUT_FILE = Path("data/raw_services.jsonl")


def read_sources():
    """Строки реестра, кроме отклонённых источников."""
    with open(SOURCES_FILE, encoding="utf-8", newline="") as f:
        return [row for row in csv.DictReader(f) if row["status"] != "rejected"]


def read_fetched():
    """Последняя запись журнала загрузок для каждого источника."""
    fetched = {}
    with open(MANIFEST_FILE, encoding="utf-8") as f:
        for line in f:
            entry = json.loads(line)
            fetched[entry["source_id"]] = entry
    return fetched


def make_record_id(source_id, section_path, raw_name, occurrence):
    """Постоянный номер записи: хеш от источника, раздела, названия и номера повтора.

    Номер повтора нужен, когда в одном разделе стоят две одинаковые строки: первая получает 1,
    вторая 2. Пока строка на сайте не изменилась, её номер записи остаётся тем же при любом
    числе перезапусков.
    """
    key = "|".join([source_id, " > ".join(section_path), raw_name, str(occurrence)])
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def extract_source(source, fetched):
    """Все записи одного источника. Пустой список, если страницы или способа разбора нет."""
    source_id = source["source_id"]
    page = RAW_DIR / source_id / "page.html"
    if source_id not in fetched or not page.exists():
        print(source_id, "- страница не скачана, пропускаю")
        return []

    soup = BeautifulSoup(page.read_bytes(), "html.parser")
    items = parse_page(source_id, soup)
    if items is None:
        print(source_id, "- способа разбора нет, пропускаю")
        return []

    records = []
    seen = {}
    for number, item in enumerate(items, start=1):
        same = (tuple(item["section_path"]), item["raw_name"])
        seen[same] = seen.get(same, 0) + 1
        record = {
            "record_id": make_record_id(source_id, item["section_path"], item["raw_name"], seen[same]),
            "source_id": source_id,
            "company": source["company"],
            "city": source["city"],
            "url": source["url"],
            "fetched_at": fetched[source_id]["fetched_at"],
            "split": source["split"],
            "dup_in_research": False,
            "section_path": item["section_path"],
            "row_number": number,
            "raw_name": item["raw_name"],
            "raw_note": item["raw_note"],
            "raw_price": item["raw_price"],
            "raw_unit": item["raw_unit"],
            "category": guess_category(item["raw_name"], item["section_path"]),
            "name_norm": None,
            "group_id": None,
        }
        records.append(record)
    print(source_id, len(records))
    return records


def mark_duplicates(records):
    """Помечает контрольные записи, чьё название слово в слово есть в исследовательской части.

    Условие кейса: точные дубли должны остаться в одной части. Такие записи при проверке
    качества из контрольной части исключаются.
    """
    research_names = set()
    for record in records:
        if record["split"] == "research":
            research_names.add(" ".join(record["raw_name"].lower().split()))
    for record in records:
        if record["split"] == "control":
            name = " ".join(record["raw_name"].lower().split())
            record["dup_in_research"] = name in research_names


def extract_all(sources):
    """Записи всех переданных источников."""
    fetched = read_fetched()
    records = []
    for source in sources:
        records.extend(extract_source(source, fetched))
    mark_duplicates(records)
    return records


def main():
    records = extract_all(read_sources())

    with open(OUT_FILE, "w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    print("записей:", len(records), "->", OUT_FILE)


if __name__ == "__main__":
    main()
