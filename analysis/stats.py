"""Uncertainty and adjustment. SQL produces the counts. This module does not."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd


def wilson(k: float, n: float, z: float = 1.96) -> tuple[float, float]:
    if n <= 0:
        return (math.nan, math.nan)
    p = k / n
    den = 1 + z * z / n
    center = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return center - half, center + half


def wald_rd(k1: float, n1: float, k0: float, n0: float, z: float = 1.96) -> tuple[float, float, float]:
    """Risk difference p1 - p0, with a Wald interval. Sample sizes here are large."""
    p1, p0 = k1 / n1, k0 / n0
    rd = p1 - p0
    se = math.sqrt(p1 * (1 - p1) / n1 + p0 * (1 - p0) / n0)
    return rd, rd - z * se, rd + z * se


def katz_rr(k_num: float, n_num: float, k_den: float, n_den: float, z: float = 1.96) -> tuple[float, float, float]:
    """Risk ratio (k_num/n_num) / (k_den/n_den), Katz log interval."""
    p1, p0 = k_num / n_num, k_den / n_den
    rr = p1 / p0
    se = math.sqrt(1 / k_num - 1 / n_num + 1 / k_den - 1 / n_den)
    return rr, math.exp(math.log(rr) - z * se), math.exp(math.log(rr) + z * se)


def design_matrix(df: pd.DataFrame, treat: str, factors: list[tuple[str, str]]) -> tuple[np.ndarray, list[str]]:
    """Intercept, treatment, and drop-one dummies. `factors` is (column, reference level)."""
    pieces = [np.ones(len(df)), df[treat].to_numpy(dtype=float)]
    names = ["intercept", treat]
    for col, ref in factors:
        levels = [lv for lv in sorted(df[col].unique()) if lv != ref]
        for lv in levels:
            pieces.append((df[col] == lv).to_numpy(dtype=float))
            names.append(f"{col}[{lv}]")
    return np.column_stack(pieces), names


def ols(X: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    with np.errstate(over="ignore", divide="ignore", invalid="ignore"):
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        if not np.isfinite(beta).all():
            raise np.linalg.LinAlgError("non-finite least squares")
        resid = y - X @ beta
        n, k = X.shape
        sigma2 = float(resid @ resid) / (n - k)
        cov = sigma2 * np.linalg.inv(X.T @ X)
        se = np.sqrt(np.diag(cov))
    if not np.isfinite(se).all():
        raise np.linalg.LinAlgError("non-finite least squares")
    return beta, se


def irls(X: np.ndarray, y: np.ndarray, max_iter: int = 40) -> tuple[np.ndarray, np.ndarray]:
    beta = np.zeros(X.shape[1])
    with np.errstate(over="ignore", divide="ignore", invalid="ignore"):
        for _ in range(max_iter):
            eta = np.clip(X @ beta, -20, 20)
            p = 1 / (1 + np.exp(-eta))
            w = np.clip(p * (1 - p), 1e-6, None)
            z = eta + (y - p) / w
            beta_new = np.linalg.solve(X.T @ (X * w[:, None]), X.T @ (w * z))
            if not np.isfinite(beta_new).all() or np.max(np.abs(beta_new)) > 20:
                raise np.linalg.LinAlgError("unstable logistic fit")
            if np.max(np.abs(beta_new - beta)) < 1e-8:
                beta = beta_new
                break
            beta = beta_new
        eta = np.clip(X @ beta, -20, 20)
        p = 1 / (1 + np.exp(-eta))
        w = np.clip(p * (1 - p), 1e-6, None)
        cov = np.linalg.inv(X.T @ (X * w[:, None]))
        se = np.sqrt(np.diag(cov))
    if not np.isfinite(beta).all() or not np.isfinite(se).all():
        raise np.linalg.LinAlgError("unstable logistic fit")
    return beta, se


def ame_binary(X: np.ndarray, beta: np.ndarray, col: int = 1) -> float:
    """Average change in predicted probability when column `col` goes from 0 to 1."""
    x1 = X.copy()
    x0 = X.copy()
    x1[:, col] = 1.0
    x0[:, col] = 0.0

    def prob(m: np.ndarray) -> np.ndarray:
        with np.errstate(over="ignore", divide="ignore", invalid="ignore"):
            raw = m @ beta
        eta = np.clip(np.nan_to_num(raw, nan=0.0, posinf=20, neginf=-20), -20, 20)
        return 1 / (1 + np.exp(-eta))

    return float((prob(x1) - prob(x0)).mean())


def bootstrap_ame(
    X: np.ndarray,
    y: np.ndarray,
    col: int = 1,
    reps: int = 250,
    seed: int = 7,
) -> tuple[float, float, float]:
    rng = np.random.default_rng(seed)
    point_beta, _ = irls(X, y)
    point = ame_binary(X, point_beta, col)
    draws = []
    n = len(y)
    for _ in range(reps):
        idx = rng.integers(0, n, n)
        try:
            beta, _ = irls(X[idx], y[idx])
            draw = ame_binary(X[idx], beta, col)
        except np.linalg.LinAlgError:
            continue
        if not np.isfinite(draw):
            continue
        draws.append(draw)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    return point, float(lo), float(hi)


def standardize(
    df: pd.DataFrame,
    treat: str,
    outcome: str,
    strata: list[str],
    min_arm: int = 25,
) -> dict:
    """Direct standardization. Weights are the stratum's share of covered users."""
    rows = []
    for _, g in df.groupby(strata, dropna=False):
        treated = g[g[treat] == 1]
        control = g[g[treat] == 0]
        if len(treated) < min_arm or len(control) < min_arm:
            continue
        rows.append(
            (
                len(g),
                float(treated[outcome].mean()),
                float(control[outcome].mean()),
            )
        )
    if not rows:
        raise RuntimeError(f"No stratum met min_arm={min_arm} for {outcome}.")
    tab = np.array(rows, dtype=float)
    w = tab[:, 0] / tab[:, 0].sum()
    mean_t = float((tab[:, 1] * w).sum())
    mean_c = float((tab[:, 2] * w).sum())
    return {
        "strata_used": int(len(rows)),
        "users_covered": int(tab[:, 0].sum()),
        "users_total": int(len(df)),
        "mean_treated": mean_t,
        "mean_control": mean_c,
        "difference_treated_minus_control": mean_t - mean_c,
    }


def n_per_arm(p_control: float, p_treat: float, alpha: float = 0.05, power: float = 0.8) -> int:
    z_a = 1.959963984540054
    z_b = 0.8416212335729143
    var = p_control * (1 - p_control) + p_treat * (1 - p_treat)
    return math.ceil((z_a + z_b) ** 2 * var / (p_treat - p_control) ** 2)


def mde(n: int, p_control: float, alpha: float = 0.05, power: float = 0.8) -> float:
    """Smallest absolute lift detectable at the given per-arm n. Binary search."""
    lo, hi = 0.001, min(0.5, 1 - p_control - 0.001)
    for _ in range(40):
        mid = (lo + hi) / 2
        if n_per_arm(p_control, p_control + mid, alpha, power) <= n:
            hi = mid
        else:
            lo = mid
    return hi


def break_even_lift(natural: float, gap: float, causal: float, credit: float, redemption: float, message: float) -> float | None:
    """Incremental rebook rate where program contribution equals program cost.

    Returns None when one extra second booking is worth less than the credit
    paid on that booking. No lift can close the gap in that case.
    """
    denominator = gap * causal - redemption * credit
    if denominator <= 0:
        return None
    return (natural * redemption * credit + message) / denominator


def program_math(
    eligible: float,
    natural: float,
    gap: float,
    churn_gap: float,
    lift: float,
    causal: float,
    credit: float,
    redemption: float,
    message: float,
) -> dict:
    benefit = eligible * lift * gap * causal
    retained = eligible * lift * churn_gap * causal
    redeemers = eligible * (natural + lift) * redemption
    cost = redeemers * credit + eligible * message
    return {
        "lift": lift,
        "causal_share": causal,
        "credit": credit,
        "benefit": benefit,
        "retained_customers": retained,
        "redeemers": redeemers,
        "cost": cost,
        "net": benefit - cost,
        "benefit_cost": None if cost == 0 else benefit / cost,
    }
