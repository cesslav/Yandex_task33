"""Замеры времени и памяти на нескольких объёмах.

Что измеряется:
- извлечение записей из сохранённых страниц (collect/extract.py) для первых 5, 10, 20
  и всех источников реестра. Время — лучшее из трёх прогонов, память — пик по tracemalloc;
- загрузка страниц: время каждого запроса уже записано в журнале загрузок, здесь оно сводится.

Запуск из корня проекта:

    python bench/measure.py

Результаты пишутся в bench/results.csv и bench/fetch_times.csv.
"""
import contextlib
import csv
import io
import json
import sys
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, "collect")
import extract  # noqa: E402

VOLUMES = [5, 10, 20, 0]  # 0 означает «все источники»
RUNS = 3
RESULTS_FILE = Path("bench/results.csv")
FETCH_TIMES_FILE = Path("bench/fetch_times.csv")


def run_quietly(sources):
    """Запускает извлечение и прячет его печать, чтобы она не мешала замеру."""
    with contextlib.redirect_stdout(io.StringIO()):
        return extract.extract_all(sources)


def measure_extraction(sources):
    best = None
    records = []
    for _ in range(RUNS):
        started = time.perf_counter()
        records = run_quietly(sources)
        seconds = time.perf_counter() - started
        if best is None or seconds < best:
            best = seconds

    # Память меряем отдельным прогоном: tracemalloc замедляет программу.
    tracemalloc.start()
    run_quietly(sources)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()

    html_bytes = sum((extract.RAW_DIR / source["source_id"] / "page.html").stat().st_size for source in sources)
    return {
        "sources": len(sources),
        "html_kb": round(html_bytes / 1024),
        "records": len(records),
        "seconds": round(best, 3),
        "records_per_second": round(len(records) / best),
        "peak_memory_mb": round(peak / 1024 / 1024, 1),
    }


def main():
    sources = extract.read_sources()

    results = []
    for volume in VOLUMES:
        subset = sources[:volume] if volume else sources
        if results and len(subset) == results[-1]["sources"]:
            continue  # источников меньше, чем просили: такой объём уже измерен
        results.append(measure_extraction(subset))

    with open(RESULTS_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)

    print("Извлечение (лучшее время из", RUNS, "прогонов):")
    for row in results:
        print(" ", row)

    # Загрузка: берём последнюю запись журнала для каждого источника.
    fetched = extract.read_fetched()
    rows = [{"source_id": source_id, "bytes": entry["bytes"], "seconds": entry["seconds"]}
            for source_id, entry in fetched.items()]
    with open(FETCH_TIMES_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["source_id", "bytes", "seconds"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    total_seconds = sum(row["seconds"] for row in rows)
    total_bytes = sum(row["bytes"] for row in rows)
    slowest = max(rows, key=lambda row: row["seconds"])
    print("Загрузка:", len(rows), "страниц,", round(total_bytes / 1024), "КБ,",
          round(total_seconds, 1), "с чистого времени запросов без пауз")
    print("  самая медленная:", slowest["source_id"], slowest["seconds"], "с")


if __name__ == "__main__":
    main()
