import pandas as pd

from governance.profiler import profile_dataframe


def test_basic_counts():
    df = pd.DataFrame({"a": [1, 2, 3, None], "b": ["x", "y", "z", "w"]})
    p = profile_dataframe(df)
    assert (p.n_rows, p.n_cols) == (4, 2)
    a = p.columns[0]
    assert a.missing_count == 1 and a.missing_pct == 0.25
    assert a.unique_count == 3
    assert p.overall_missing_pct == 0.125


def test_dtypes():
    df = pd.DataFrame({"i": [1, 2], "f": [1.5, 2.5], "s": ["a", "b"], "b": [True, False],
                       "d": pd.to_datetime(["2024-01-01", "2024-02-01"])})
    types = {c.name: c.dtype for c in profile_dataframe(df).columns}
    assert types == {"i": "tam sayı", "f": "ondalık", "s": "metin", "b": "boolean", "d": "tarih"}


def test_quality_issues_detected():
    df = pd.DataFrame({
        "bos": [None] * 5,
        "seyrek": [1, None, None, None, 5],
        "sabit": ["TR"] * 5,
        "ok": [1, 2, 3, 4, 5],
    })
    df = pd.concat([df, df.tail(1)], ignore_index=True)
    issues = " ".join(profile_dataframe(df).quality_issues)
    assert "'bos' kolonu tamamen boş" in issues
    assert "'seyrek' kolonunda boş oranı yüksek" in issues
    assert "'sabit' kolonu tek bir değer" in issues
    assert "1 tekrar eden satır" in issues
    assert "'ok'" not in issues


def test_threshold_respected():
    df = pd.DataFrame({"x": [1, None, 3, 4, 5]})  # %20 boş
    assert profile_dataframe(df, missing_threshold=0.2).quality_issues == []
    assert profile_dataframe(df, missing_threshold=0.1).quality_issues


def test_empty_dataframe():
    p = profile_dataframe(pd.DataFrame())
    assert p.n_rows == 0 and p.columns == [] and p.quality_issues == []


def test_empty_rows_with_columns():
    p = profile_dataframe(pd.DataFrame({"a": [], "b": []}))
    assert p.n_rows == 0 and p.n_cols == 2 and p.overall_missing_pct == 0.0
