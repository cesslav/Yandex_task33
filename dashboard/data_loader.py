"""Загрузка и подготовка данных для аналитического дашборда кейса 03."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
BENCH_DIR = ROOT / "bench"
LOG_DIR = ROOT / "logs"


def read_jsonl(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return pd.DataFrame(rows)


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, encoding="utf-8-sig").fillna("")


def load_data() -> dict[str, pd.DataFrame]:
    records = read_jsonl(DATA_DIR / "raw_services.jsonl")
    sources = read_csv(DATA_DIR / "sources.csv")
    benchmark = read_csv(BENCH_DIR / "results.csv")
    fetch_times = read_csv(BENCH_DIR / "fetch_times.csv")
    errors = read_jsonl(LOG_DIR / "errors.jsonl")

    if not records.empty:
        for col in ["category", "city", "company", "split", "source_id"]:
            if col in records:
                records[col] = records[col].fillna("Не указано").replace("", "Не указано")
        if "dup_in_research" in records:
            records["dup_in_research"] = records["dup_in_research"].astype(str).str.lower().isin(["true", "1", "yes"])

    for frame, columns in [
        (benchmark, ["sources", "html_kb", "records", "seconds", "records_per_second", "peak_memory_mb"]),
        (fetch_times, ["bytes", "seconds"]),
    ]:
        for col in columns:
            if col in frame:
                frame[col] = pd.to_numeric(frame[col], errors="coerce")

    return {"records": records, "sources": sources, "benchmark": benchmark,
            "fetch_times": fetch_times, "errors": errors}
