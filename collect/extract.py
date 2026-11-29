import csv
import json
from pathlib import Path

from bs4 import BeautifulSoup

SOURCE_ID = "avtolekarsto"
HTML_FILE = Path("data/raw_html") / SOURCE_ID / "page.html"
SOURCES_FILE = Path("data/sources.csv")
MANIFEST_FILE = Path("data/fetch_manifest.jsonl")
OUT_FILE = Path("data/raw_services.jsonl")

with open(SOURCES_FILE, encoding="utf-8", newline="") as f:
    for row in csv.DictReader(f):
        if row["source_id"] == SOURCE_ID:
            source = row

with open(MANIFEST_FILE, encoding="utf-8") as f:
    for line in f:
        entry = json.loads(line)
        if entry["source_id"] == SOURCE_ID:
            fetched = entry

html = HTML_FILE.read_bytes()
soup = BeautifulSoup(html, "html.parser")

table = soup.find("div", class_="table-wrap").find("table")
rows = table.find_all("tr")

page_title = soup.find("h1").get_text(strip=True)
table_title = table.find_previous("h2").get_text(strip=True)
section_path = [page_title, table_title]

records = []
for number, row in enumerate(rows, start=1):
    cells = row.find_all("td")
    record = {
        "source_id": SOURCE_ID,
        "company": source["company"],
        "city": source["city"],
        "url": source["url"],
        "fetched_at": fetched["fetched_at"],
        "section_path": section_path,
        "row_number": number,
        "raw_name": cells[0].get_text(strip=True),
        "raw_note": "",
        "raw_price": cells[1].get_text(strip=True),
        "raw_unit": "",
        "category": None,
        "name_norm": None,
        "group_id": None,
    }
    records.append(record)

with open(OUT_FILE, "w", encoding="utf-8") as f:
    for record in records:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

print("записей:", len(records), "->", OUT_FILE)
