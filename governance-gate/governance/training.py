"""Model eğitimi ve değerlendirme (scikit-learn). MLflow'dan bağımsız tutulur."""
from __future__ import annotations

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

RANDOM_STATE = 42


def split(df: pd.DataFrame, ds_cfg: dict, test_size: float = 0.25):
    features = ds_cfg["categorical"] + ds_cfg["numeric"]
    X, y = df[features], df[ds_cfg["target"]]
    return train_test_split(X, y, test_size=test_size, random_state=RANDOM_STATE, stratify=y)


def build_pipeline(ds_cfg: dict, C: float = 1.0) -> Pipeline:
    pre = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), ds_cfg["categorical"]),
        ("num", StandardScaler(), ds_cfg["numeric"]),
    ])
    return Pipeline([("pre", pre), ("clf", LogisticRegression(C=C, max_iter=1000))])


def parity_gap(y_pred, groups: pd.Series) -> tuple[float, dict]:
    """Gruplar arası pozitif tahmin oranının en büyük farkı (demographic parity difference)."""
    rates = pd.Series(y_pred, index=groups.index).groupby(groups).mean()
    rates_dict = {str(k): round(float(v), 4) for k, v in rates.items()}
    return round(float(rates.max() - rates.min()), 4), rates_dict


def evaluate(model: Pipeline, X_test: pd.DataFrame, y_test: pd.Series,
             groups: pd.Series | None = None) -> dict:
    """groups: hassas özellik (ör. yaş grubu). Modele girmese de adalet ölçümü için kullanılır."""
    proba = model.predict_proba(X_test)[:, 1]
    pred = (proba >= 0.5).astype(int)
    out = {
        "roc_auc": round(float(roc_auc_score(y_test, proba)), 4),
        "accuracy": round(float(accuracy_score(y_test, pred)), 4),
        "f1": round(float(f1_score(y_test, pred)), 4),
        "n_test": int(len(y_test)),
    }
    if groups is not None:
        gap, rates = parity_gap(pred, groups.loc[X_test.index])
        out["parity_gap"] = gap
        out["positive_rate_by_group"] = rates
    else:
        out["parity_gap"] = 0.0
        out["positive_rate_by_group"] = {}
    return out
