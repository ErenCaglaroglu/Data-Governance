import pandas as pd

from governance.policy import load_yaml
from governance.training import build_pipeline, evaluate, parity_gap, split
from scripts.make_data import generate, to_clean


def test_parity_gap():
    groups = pd.Series(["a", "a", "b", "b"])
    gap, rates = parity_gap([1, 1, 0, 1], groups)
    assert gap == 0.5 and rates == {"a": 1.0, "b": 0.5}


def test_training_produces_signal_and_fairness_metric():
    df = to_clean(generate(n=1500, seed=3))
    cfg = load_yaml("config/datasets/clean.yaml")
    X_tr, X_te, y_tr, y_te = split(df, cfg)
    assert "yas_grubu" not in X_tr.columns  # hassas özellik modele girmiyor
    m = build_pipeline(cfg).fit(X_tr, y_tr)
    out = evaluate(m, X_te, y_te, df["yas_grubu"])
    assert out["roc_auc"] > 0.65
    assert set(out["positive_rate_by_group"]) == {"18-29", "30-44", "45-59", "60+"}
