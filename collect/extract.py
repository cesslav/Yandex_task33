import csv
import json
from pathlib import Path

from bs4 import BeautifulSoup

RAW_DIR = Path("data/raw_html")
SOURCES_FILE = Path("data/sources.csv")
MANIFEST_FILE = Path("data/fetch_manifest.jsonl")
OUT_FILE = Path("data/raw_services.jsonl")


def find_source(source_id):
    with open(SOURCES_FILE, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row["source_id"] == source_id:
                return row


def find_fetched(source_id):
    found = None
    with open(MANIFEST_FILE, encoding="utf-8") as f:
        for line in f:
            entry = json.loads(line)
            if entry["source_id"] == source_id:
                found = entry
    return found


def parse_avtolekarsto(soup):
    table = soup.find("div", class_="table-wrap").find("table")
    page_title = soup.find("h1").get_text(strip=True)
    table_title = table.find_previous("h2").get_text(strip=True)

    items = []
    for row in table.find_all("tr"):
        cells = row.find_all("td")
        item = {
            "section_path": [page_title, table_title],
            "raw_name": cells[0].get_text(strip=True),
            "raw_note": "",
            "raw_price": cells[1].get_text(strip=True),
            "raw_unit": "",
        }
        items.append(item)
    return items


def parse_nizhnekamsk_auto(soup):
    table = soup.find("table", class_="zebra")

    items = []
    section = ""
    labels = []
    for row in table.find_all("tr"):
        texts = []
        for cell in row.find_all("td"):
            texts.append(cell.get_text(strip=True))

        if len(texts) == 1:  # заголовок раздела
            section = texts[0]
        elif texts[0] == "Наименование работ":  # шапка таблицы
            labels = texts[1:]
        else:  # строка прайса
            prices = []
            for label, value in zip(labels, texts[1:]):
                prices.append(label + ": " + value)
            item = {
                "section_path": [section],
                "raw_name": texts[0],
                "raw_note": "",
                "raw_price": "; ".join(prices),
                "raw_unit": "",
            }
            items.append(item)
    return items


def parse_avto_bars(soup):
    page_title = soup.find("h1").get_text(strip=True)
    table = soup.find("div", class_="entry-content").find("table")

    items = []
    section = ""
    for row in table.find_all("tr"):
        texts = []
        for cell in row.find_all("td"):
            texts.append(cell.get_text(strip=True))

        if texts[0] == "Наименование работ":  # шапка таблицы
            continue
        elif len(texts) == 1:  # вторая цена предыдущей услуги
            items[-1]["raw_price"] += "; " + texts[0]
        elif texts[1] == "":  # заголовок раздела: цена пустая
            section = texts[0]
        else:  # строка прайса
            item = {
                "section_path": [page_title, section],
                "raw_name": texts[0],
                "raw_note": "",
                "raw_price": texts[1],
                "raw_unit": "",
            }
            items.append(item)
    return items


def extract_source(source_id, parse):
    source = find_source(source_id)
    fetched = find_fetched(source_id)

    html = (RAW_DIR / source_id / "page.html").read_bytes()
    soup = BeautifulSoup(html, "html.parser")

    records = []
    for number, item in enumerate(parse(soup), start=1):
        record = {
            "source_id": source_id,
            "company": source["company"],
            "city": source["city"],
            "url": source["url"],
            "fetched_at": fetched["fetched_at"],
            "section_path": item["section_path"],
            "row_number": number,
            "raw_name": item["raw_name"],
            "raw_note": item["raw_note"],
            "raw_price": item["raw_price"],
            "raw_unit": item["raw_unit"],
            "category": None,
            "name_norm": None,
            "group_id": None,
        }
        records.append(record)

    print(source_id, len(records))
    return records


records = []
records.extend(extract_source("avtolekarsto", parse_avtolekarsto))
records.extend(extract_source("nizhnekamsk-auto", parse_nizhnekamsk_auto))
records.extend(extract_source("avto-bars", parse_avto_bars))

with open(OUT_FILE, "w", encoding="utf-8") as f:
    for record in records:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

print("записей:", len(records), "->", OUT_FILE)
