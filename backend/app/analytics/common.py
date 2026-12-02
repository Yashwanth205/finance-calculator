from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from ..config import DB_PATH
from ..database import get_active_dataset, get_duckdb_connection, sqlite_cursor


def load_active_frames(db_path: Path = DB_PATH) -> tuple[dict[str, Any], pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Fetch active dataset metadata and its tables via DuckDB attached to SQLite."""
    with sqlite_cursor(db_path) as conn:
        dataset = get_active_dataset(conn)
    if dataset is None:
        raise RuntimeError("No active dataset found in SQLite.")

    ds_id = dataset["dataset_id"]
    con = get_duckdb_connection(db_path)
    try:
        ws = con.execute(
            "SELECT * FROM workspaces WHERE dataset_id = ?", [ds_id]
        ).df()
        inv = con.execute(
            "SELECT * FROM invoices WHERE dataset_id = ?", [ds_id]
        ).df()
        pay = con.execute(
            "SELECT * FROM referral_payouts WHERE dataset_id = ?", [ds_id]
        ).df()
    finally:
        con.close()

    return dataset, ws, inv, pay


def wilson_ci(successes: int, total: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """Return 95% Wilson score confidence interval (lower, upper) in [0, 1]."""
    if total <= 0:
        return (0.0, 0.0)
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def two_proportion_z_test(s1: int, n1: int, s2: int, n2: int) -> dict[str, float]:
    """Two-sided two-proportion z-test comparing group 2 (treatment) vs group 1 (control)."""
    if n1 <= 0 or n2 <= 0:
        return {
            "p1": 0.0,
            "p2": 0.0,
            "diff": 0.0,
            "z_stat": 0.0,
            "p_value": 1.0,
            "ci_low": 0.0,
            "ci_high": 0.0,
        }

    p1 = s1 / n1
    p2 = s2 / n2
    diff = p2 - p1
    p_pool = (s1 + s2) / (n1 + n2)
    se_pool = math.sqrt(max(1e-12, p_pool * (1.0 - p_pool) * (1.0 / n1 + 1.0 / n2)))
    z_stat = diff / se_pool if se_pool > 0 else 0.0
    p_value = float(2.0 * (1.0 - stats.norm.cdf(abs(z_stat))))

    se_unpooled = math.sqrt(max(1e-12, (p1 * (1.0 - p1)) / n1 + (p2 * (1.0 - p2)) / n2))
    z_crit = 1.959963984540054
    return {
        "p1": float(p1),
        "p2": float(p2),
        "diff": float(diff),
        "z_stat": float(z_stat),
        "p_value": p_value,
        "ci_low": float(diff - z_crit * se_unpooled),
        "ci_high": float(diff + z_crit * se_unpooled),
    }


def welch_t_test(a: np.ndarray, b: np.ndarray) -> dict[str, float]:
    """Two-sided Welch's t-test comparing array b vs array a."""
    if len(a) < 2 or len(b) < 2:
        return {"mean_a": 0.0, "mean_b": 0.0, "diff": 0.0, "t_stat": 0.0, "p_value": 1.0}
    res = stats.ttest_ind(b, a, equal_var=False, nan_policy="omit")
    mean_a = float(np.mean(a))
    mean_b = float(np.mean(b))
    return {
        "mean_a": mean_a,
        "mean_b": mean_b,
        "diff": mean_b - mean_a,
        "t_stat": float(res.statistic),
        "p_value": float(res.pvalue),
    }
