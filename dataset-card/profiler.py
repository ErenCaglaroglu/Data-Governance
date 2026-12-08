"""Veri seti profili ve basit kalite kontrolleri."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict

import pandas as pd

DEFAULT_MISSING_THRESHOLD = 0.20  # %20 üstü boş oran kalite uyarısı üretir


@dataclass
class ColumnProfile:
    name: str
    dtype: str
    missing_count: int
    missing_pct: float
    unique_count: int
    sample_values: list[str] = field(default_factory=list)


@dataclass
class DatasetProfile:
    n_rows: int
    n_cols: int
    duplicate_rows: int
    columns: list[ColumnProfile]
    quality_issues: list[str]
    overall_missing_pct: float

    def to_dict(self) -> dict:
        return asdict(self)


def _friendly_dtype(series: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_integer_dtype(series):
        return "tam sayı"
    if pd.api.types.is_float_dtype(series):
        return "ondalık"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "tarih"
    return "metin"


def profile_dataframe(df: pd.DataFrame,
                      missing_threshold: float = DEFAULT_MISSING_THRESHOLD) -> DatasetProfile:
    n_rows, n_cols = df.shape
    columns: list[ColumnProfile] = []
    issues: list[str] = []

    for col in df.columns:
        s = df[col]
        missing = int(s.isna().sum())
        missing_pct = (missing / n_rows) if n_rows else 0.0
        non_null = s.dropna()
        unique = int(non_null.nunique())
        samples = [str(v) for v in non_null.drop_duplicates().head(3).tolist()]
        columns.append(ColumnProfile(
            name=str(col),
            dtype=_friendly_dtype(s),
            missing_count=missing,
            missing_pct=round(missing_pct, 4),
            unique_count=unique,
            sample_values=samples,
        ))

        if n_rows and missing == n_rows:
            issues.append(f"'{col}' kolonu tamamen boş.")
        elif missing_pct > missing_threshold:
            issues.append(f"'{col}' kolonunda boş oranı yüksek: %{missing_pct * 100:.1f}.")
        if n_rows and unique == 1:
            issues.append(f"'{col}' kolonu tek bir değer içeriyor (bilgi taşımıyor olabilir).")

    duplicates = int(df.duplicated().sum()) if n_rows else 0
    if duplicates:
        issues.append(f"{duplicates} tekrar eden satır var.")

    total_cells = n_rows * n_cols
    overall_missing = (int(df.isna().sum().sum()) / total_cells) if total_cells else 0.0

    return DatasetProfile(
        n_rows=n_rows,
        n_cols=n_cols,
        duplicate_rows=duplicates,
        columns=columns,
        quality_issues=issues,
        overall_missing_pct=round(overall_missing, 4),
    )
