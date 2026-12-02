"""Расчёт описательных метрик текущего этапа сбора данных."""
from __future__ import annotations

import pandas as pd


def overview_metrics(records: pd.DataFrame, sources: pd.DataFrame, errors: pd.DataFrame) -> dict:
    if records.empty:
        return {}

    split = records.get("split", pd.Series(index=records.index, dtype=str))
    successful = sources[sources.get("status", pd.Series(index=sources.index, dtype=str)).isin(["ok", "pilot"])] if not sources.empty else pd.DataFrame()
    raw_names = records.get("raw_name", pd.Series(index=records.index, dtype=str)).fillna("").astype(str).str.strip()
    dup = records.get("dup_in_research", pd.Series(False, index=records.index)).fillna(False).astype(bool)

    return {
        "records": int(len(records)),
        "companies": int(records.get("company", pd.Series(dtype=str)).nunique()),
        "cities": int(records.get("city", pd.Series(dtype=str)).nunique()),
        "source_pages": int(records.get("source_id", pd.Series(dtype=str)).nunique()),
        "exact_unique_names": int(raw_names[raw_names.ne("")].nunique()),
        "research": int((split == "research").sum()),
        "control": int((split == "control").sum()),
        "research_companies": int(records.loc[split == "research", "company"].nunique()) if "company" in records else 0,
        "control_companies": int(records.loc[split == "control", "company"].nunique()) if "company" in records else 0,
        "duplicate_control": int(dup.sum()),
        "normalized": int(records.get("name_norm", pd.Series(index=records.index, dtype=object)).notna().sum()),
        "grouped": int(records.get("group_id", pd.Series(index=records.index, dtype=object)).notna().sum()),
        "successful_source_candidates": int(len(successful)),
        "source_candidates": int(len(sources)),
        "error_events": int(len(errors)),
    }


def category_table(records: pd.DataFrame) -> pd.DataFrame:
    if records.empty:
        return pd.DataFrame(columns=["category", "records", "unique_names"])
    return (records.groupby("category", dropna=False)
            .agg(records=("record_id", "count"), unique_names=("raw_name", "nunique"))
            .sort_values("records", ascending=False).reset_index())
