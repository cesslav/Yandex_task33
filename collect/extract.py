import json
from pathlib import Path

from bs4 import BeautifulSoup

SOURCE_ID = "avtolekarsto"
HTML_FILE = Path("data/raw_html") / SOURCE_ID / "page.html"
OUT_FILE = Path("data/raw_services.jsonl")

html = HTML_FILE.read_bytes()
soup = BeautifulSoup(html, "html.parser")

table = soup.find("div", class_="table-wrap").find("table")
rows = table.find_all("tr")

records = []
for number, row in enumerate(rows, start=1):
    cells = row.find_all("td")
    record = {
        "source_id": SOURCE_ID,
        "row_number": number,
        "raw_name": cells[0].get_text(strip=True),
        "raw_price": cells[1].get_text(strip=True),
    }
    records.append(record)

with open(OUT_FILE, "w", encoding="utf-8") as f:
    for record in records:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

print("записей:", len(records), "->", OUT_FILE)
