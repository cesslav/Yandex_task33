import csv
import json
import random
import time
from datetime import datetime
from pathlib import Path

import requests

HEADERS = {"User-Agent": "case03-study-collector/0.1"}
RAW_DIR = Path("data/raw_html")
SOURCES_FILE = Path("data/sources.csv")
MANIFEST_FILE = Path("data/fetch_manifest.jsonl")
ERRORS_FILE = Path("logs/errors.jsonl")


def log_error(source_id, url, message):
    record = {
        "source_id": source_id,
        "url": url,
        "error": message,
        "failed_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    ERRORS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(ERRORS_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    print("ошибка:", source_id, message)


def download(source_id, url):
    out_file = RAW_DIR / source_id / "page.html"

    if out_file.exists():
        print("уже скачано, пропускаю:", out_file)
        return

    try:
        response = requests.get(url, headers=HEADERS, timeout=20)
    except requests.RequestException as error:
        log_error(source_id, url, type(error).__name__)
        return

    print(response.status_code)

    if response.status_code == 200:
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_bytes(response.content)
        print("сохранено:", out_file, len(response.content), "байт")

        record = {
            "source_id": source_id,
            "url": url,
            "status": response.status_code,
            "fetched_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "bytes": len(response.content),
            "file": str(out_file),
        }
        with open(MANIFEST_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    else:
        log_error(source_id, url, "HTTP " + str(response.status_code))

    pause = random.uniform(2, 5)
    print("пауза", round(pause, 1), "с")
    time.sleep(pause)


with open(SOURCES_FILE, encoding="utf-8", newline="") as f:
    for row in csv.DictReader(f):
        download(row["source_id"], row["url"])
