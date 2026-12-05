"""Turn the spine into the numbers the memo is allowed to quote."""

from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd

from stats import (
    ame_binary,
    bootstrap_ame,
    break_even_lift,
    design_matrix,
    irls,
    katz_rr,
    mde,
    n_per_arm,
    ols,
    program_math,
    standardize,
    wald_rd,
    wilson,
)

CADENCE = ("cleaning", "beauty", "tutoring")
FACTORS = [
    ("acquisition_channel", "organic"),
    ("city", "Austin"),
    ("first_category", "cleaning"),
]
MESSAGE_COST = 0.04
REDEMPTION = 0.70
CREDIT = 10.0


def _bool(series: pd.Series) -> pd.Series:
    return series.astype(bool)


def _rate_row(name: str, k: float, n: float) -> dict:
    lo, hi = wilson(k, n)
    return {"segment": name, "users": int(n), "churned": int(k), "churn": k / n, "lo": lo, "hi": hi}


def _fit_churn(df: pd.DataFrame, extra_factors: list[tuple[str, str]] | None = None) -> dict:
    factors = FACTORS + (extra_factors or [])
    # Drop a factor whose reference level is absent in this slice.
    usable = []
    for col, ref in factors:
        levels = set(df[col].unique())
        if ref not in levels or len(levels) < 2:
            continue
        usable.append((col, ref))
    X, names = design_matrix(df, "early", usable)
    y = df["churn"].to_numpy(dtype=float)
    point, lo, hi = bootstrap_ame(X, y, col=1, reps=250, seed=7)
    beta, se = irls(X, y)
    # AME is the change in churn when early goes from 0 to 1, so it is negative.
    return {
        "ame": point,
        "ame_lo": lo,
        "ame_hi": hi,
        "churn_reduction": -point,
        "churn_reduction_lo": -hi,
        "churn_reduction_hi": -lo,
        "log_or": float(beta[1]),
        "or": float(np.exp(beta[1])),
        "or_lo": float(np.exp(beta[1] - 1.96 * se[1])),
        "or_hi": float(np.exp(beta[1] + 1.96 * se[1])),
        "names": names,
        "beta": beta,
        "se": se,
        "X_columns": usable,
    }


def _fit_payment(df: pd.DataFrame) -> dict:
    """Pay-later and promo odds, with and without the early-repeat flag."""
    work = df.copy()
    work["pay_later"] = (work["first_payment_method"] == "pay_later").astype(float)
    work["wallet"] = (work["first_payment_method"] == "wallet").astype(float)
    work["apple_pay"] = (work["first_payment_method"] == "apple_pay").astype(float)
    work["promo"] = (work["first_promo_amount"] > 0).astype(float)
    y = work["churn"].to_numpy(dtype=float)
    X, names = design_matrix(work, "pay_later", FACTORS)
    # design_matrix puts the treatment in column 1. Add the other payment flags and promo.
    extra = np.column_stack(
        [
            work["wallet"].to_numpy(dtype=float),
            work["apple_pay"].to_numpy(dtype=float),
            work["promo"].to_numpy(dtype=float),
        ]
    )
    X_full = np.column_stack([X, extra])
    beta, se = irls(X_full, y)
    # Column 1 is pay_later. Wallet and apple pay follow the dummies.
    offset = X.shape[1]
    out = {}
    for label, idx in (("pay_later", 1), ("wallet", offset), ("apple_pay", offset + 1), ("promo", offset + 2)):
        out[label] = {
            "or": float(np.exp(beta[idx])),
            "or_lo": float(np.exp(beta[idx] - 1.96 * se[idx])),
            "or_hi": float(np.exp(beta[idx] + 1.96 * se[idx])),
        }
    out["reference"] = "card, organic, Austin, cleaning, no promo"
    return out


def _ols_gap(df: pd.DataFrame, outcome: str) -> dict:
    usable = []
    for col, ref in FACTORS:
        levels = set(df[col].dropna().unique())
        if ref not in levels or len(levels) < 2:
            continue
        usable.append((col, ref))
    X, _ = design_matrix(df, "early", usable)
    y = df[outcome].to_numpy(dtype=float)
    beta, se = ols(X, y)
    return {
        "gap_early_minus_not": float(beta[1]),
        "se": float(se[1]),
        "lo": float(beta[1] - 1.96 * se[1]),
        "hi": float(beta[1] + 1.96 * se[1]),
    }


def _pooled(df: pd.DataFrame, period_col: str) -> list[dict]:
    rows = []
    for period, g in df.groupby(period_col):
        signups = float(g["signups"].sum())
        retained = float(g["retained_users"].sum())
        rows.append(
            {
                "period": int(period),
                "cohorts": int(g["cohort_month"].nunique()),
                "signups": int(signups),
                "retained": int(retained),
                "retention": retained / signups,
                "contribution": float(g["contribution"].sum()),
                "gmv": float(g["gmv"].sum()),
            }
        )
    return sorted(rows, key=lambda r: r["period"])


def build_results(con: duckdb.DuckDBPyConnection, tables: dict[str, pd.DataFrame]) -> dict:
    spine = tables["spine"].copy()
    for col in ("primary_sample", "early_repeat", "activated_30d", "eligible_day10", "churned_90d"):
        spine[col] = _bool(spine[col])
    spine["early"] = spine["early_repeat"].astype(int)
    spine["churn"] = spine["churned_90d"].astype(int)

    primary = spine[spine["primary_sample"]].copy()
    yes = primary[primary["early"] == 1]
    no = primary[primary["early"] == 0]
    k_yes, n_yes = float(yes["churn"].sum()), float(len(yes))
    k_no, n_no = float(no["churn"].sum()), float(len(no))
    rr, rr_lo, rr_hi = katz_rr(k_no, n_no, k_yes, n_yes)
    rd, rd_lo, rd_hi = wald_rd(k_no, n_no, k_yes, n_yes)

    churn_model = _fit_churn(primary)
    payment_model = _fit_payment(primary)
    std = standardize(
        primary,
        "early",
        "churn",
        ["acquisition_channel", "city", "first_category"],
        min_arm=20,
    )

    value = tables["value"].copy()
    value["early_repeat"] = _bool(value["early_repeat"])
    value["early"] = value["early_repeat"].astype(int)
    value["has_365d_followup"] = _bool(value["has_365d_followup"])

    cm90 = _ols_gap(primary.assign(contribution=primary["contribution_d31_90"]), "contribution")

    q1 = value[value["has_365d_followup"]].copy()
    cm365 = _ols_gap(q1, "contribution_d31_365")

    program = primary[
        primary["first_category"].isin(CADENCE) & (primary["city"] != "Phoenix")
    ].copy()
    program_model = _fit_churn(program)
    program_cm90 = _ols_gap(program.assign(contribution=program["contribution_d31_90"]), "contribution")
    program_q1 = q1[q1["first_category"].isin(CADENCE) & (q1["city"] != "Phoenix")].copy()
    program_cm365 = _ols_gap(program_q1, "contribution_d31_365")

    eligible = program[program["eligible_day10"]]
    natural_hits = int((eligible["early"] == 1).sum())
    eligible_n = int(len(eligible))
    natural = natural_hits / eligible_n

    # Control-arm baseline if we randomized eligible customers: their 90-day churn,
    # and the share who rebook on days 11-14 with no program.
    eligible_churn = float(eligible["churn"].mean())

    gap_365 = program_cm365["gap_early_minus_not"]
    gap_90 = program_cm90["gap_early_minus_not"]
    churn_gap = program_model["churn_reduction"]

    scenarios = []
    specs = [
        ("Reminder, conservative", 0.02, 0.50, 0.0, gap_365),
        ("Reminder, base", 0.04, 0.50, 0.0, gap_365),
        ("Reminder, using only the 60-day gap", 0.04, 0.50, 0.0, gap_90),
        ("$10 credit, low", 0.06, 0.25, CREDIT, gap_365),
        ("$10 credit, base", 0.08, 0.50, CREDIT, gap_365),
        ("$10 credit, high", 0.12, 0.75, CREDIT, gap_365),
        ("$10 credit, base, 60-day gap only", 0.08, 0.50, CREDIT, gap_90),
    ]
    for name, lift, causal, credit, gap in specs:
        row = program_math(
            eligible_n, natural, gap, churn_gap, lift, causal, credit, REDEMPTION, MESSAGE_COST
        )
        row["name"] = name
        row["value_gap"] = gap
        scenarios.append(row)

    credit_be = break_even_lift(natural, gap_365, 0.50, CREDIT, REDEMPTION, MESSAGE_COST)
    credit_be_90 = break_even_lift(natural, gap_90, 0.50, CREDIT, REDEMPTION, MESSAGE_COST)
    # A pure reminder has a trivial break-even. Still report it.
    reminder_be = break_even_lift(natural, gap_365, 0.50, 0.0, REDEMPTION, MESSAGE_COST)

    p_rebook = natural
    lift_target = 0.06
    per_arm = n_per_arm(p_rebook, p_rebook + lift_target)
    # Eligible customers arrive across 2024. Weekly rate uses the full year.
    per_week = eligible_n / 52
    weeks = per_arm * 3 / per_week
    churn_mde = mde(per_arm, eligible_churn)

    categories = []
    for cat, g in primary.groupby("first_category"):
        g_yes, g_no = g[g["early"] == 1], g[g["early"] == 0]
        ky, ny = float(g_yes["churn"].sum()), float(len(g_yes))
        kn, nn = float(g_no["churn"].sum()), float(len(g_no))
        y_lo, y_hi = wilson(ky, ny)
        n_lo, n_hi = wilson(kn, nn)
        categories.append(
            {
                "category": cat,
                "users": int(len(g)),
                "early_rate": float(g["early"].mean()),
                "n_yes": int(ny),
                "n_no": int(nn),
                "churn_yes": ky / ny,
                "churn_yes_lo": y_lo,
                "churn_yes_hi": y_hi,
                "churn_no": kn / nn,
                "churn_no_lo": n_lo,
                "churn_no_hi": n_hi,
                "rd": kn / nn - ky / ny,
                "rr": (kn / nn) / (ky / ny),
                "cm_yes": float(g_yes["contribution_d31_90"].mean()),
                "cm_no": float(g_no["contribution_d31_90"].mean()),
            }
        )

    payments = []
    for name, g in primary.groupby("first_payment_method"):
        payments.append(_rate_row(name, float(g["churn"].sum()), float(len(g))))

    devices = []
    for name, g in primary.groupby("signup_device"):
        devices.append(_rate_row(name, float(g["churn"].sum()), float(len(g))))

    promo_yes = primary[primary["first_promo_amount"] > 0]
    promo_no = primary[primary["first_promo_amount"] <= 0]

    one = primary[primary["completed_in_30d"] <= 1]
    two = primary[primary["completed_in_30d"] >= 2]

    activation_channel = (
        tables["scorecard"]
        .query("segment_family == 'activation_by_channel'")
        .sort_values("churn_rate", ascending=False)
    )
    # In that table churn_rate is the share NOT activated. Rename in the payload.
    channels = [
        {
            "channel": row.segment,
            "users": int(row.users),
            "not_activated": float(row.churn_rate),
        }
        for row in activation_channel.itertuples(index=False)
    ]

    strata = tables["strata"]
    by_channel = []
    sub = strata[strata["stratum_family"] == "channel"]
    for stratum, g in sub.groupby("stratum"):
        wide = {row.repeat_group: row for row in g.itertuples(index=False)}
        if "early_repeat" not in wide or "no_early_repeat" not in wide:
            continue
        a, b = wide["no_early_repeat"], wide["early_repeat"]
        by_channel.append(
            {
                "channel": stratum,
                "n_yes": int(b.users),
                "n_no": int(a.users),
                "churn_yes": float(b.churn_rate),
                "churn_no": float(a.churn_rate),
                "rr": float(a.churn_rate / b.churn_rate),
            }
        )

    tenure_pooled = _pooled(tables["tenure"], "tenure_period")
    calendar_pooled = _pooled(tables["calendar"], "month_index")
    january = tables["tenure"][tables["tenure"]["cohort_month"] == tables["tenure"]["cohort_month"].min()]
    january = january.sort_values("tenure_period")

    checks = tables["checks"].set_index("check_name")
    fulfill = tables["fulfillment"].sort_values("activation_rate_30d")

    n_completed = int(con.execute("SELECT count(*) FROM bookings WHERE status = 'completed'").fetchone()[0])
    n_bookings = int(con.execute("SELECT count(*) FROM bookings").fetchone()[0])

    return {
        "n_users": int(len(spine)),
        "n_bookings": n_bookings,
        "n_completed": n_completed,
        "activation_rate": float(spine["activated_30d"].mean()),
        "not_activated": float((~spine["activated_30d"]).mean()),
        "primary_n": int(len(primary)),
        "n_yes": int(n_yes),
        "n_no": int(n_no),
        "k_yes": int(k_yes),
        "k_no": int(k_no),
        "early_rate": float(primary["early"].mean()),
        "churn_yes": k_yes / n_yes,
        "churn_yes_lo": wilson(k_yes, n_yes)[0],
        "churn_yes_hi": wilson(k_yes, n_yes)[1],
        "churn_no": k_no / n_no,
        "churn_no_lo": wilson(k_no, n_no)[0],
        "churn_no_hi": wilson(k_no, n_no)[1],
        "rr": rr,
        "rr_lo": rr_lo,
        "rr_hi": rr_hi,
        "rd": rd,
        "rd_lo": rd_lo,
        "rd_hi": rd_hi,
        "cm_yes": float(yes["contribution_d31_90"].mean()),
        "cm_no": float(no["contribution_d31_90"].mean()),
        "jobs_yes": float(yes["completed_d31_90"].mean()),
        "jobs_no": float(no["completed_d31_90"].mean()),
        "model": {k: v for k, v in churn_model.items() if k not in ("beta", "se", "names")},
        "std_churn_yes": std["mean_treated"],
        "std_churn_no": std["mean_control"],
        "std_rd": std["mean_control"] - std["mean_treated"],
        "std_coverage": std["users_covered"] / std["users_total"],
        "std_strata": std["strata_used"],
        "payment_model": payment_model,
        "payments": payments,
        "devices": devices,
        "promo_yes": _rate_row("promo", float(promo_yes["churn"].sum()), float(len(promo_yes))),
        "promo_no": _rate_row("no promo", float(promo_no["churn"].sum()), float(len(promo_no))),
        "bookings_1": _rate_row("1", float(one["churn"].sum()), float(len(one))),
        "bookings_2": _rate_row("2+", float(two["churn"].sum()), float(len(two))),
        "categories": categories,
        "channels_activation": channels,
        "by_channel": by_channel,
        "cm90_all": cm90,
        "cm365_all": cm365,
        "cm365_n": int(len(q1)),
        "fulfillment": fulfill.to_dict(orient="records"),
        "tenure_pooled": tenure_pooled,
        "calendar_pooled": calendar_pooled,
        "january_tenure": [
            {"period": int(r.tenure_period), "retention": float(r.logo_retention)}
            for r in january.itertuples(index=False)
        ],
        "program": {
            "eligible": eligible_n,
            "natural_late": natural,
            "natural_hits": natural_hits,
            "fast_starters": int(len(program)),
            "churn_reduction": churn_gap,
            "churn_reduction_lo": program_model["churn_reduction_lo"],
            "churn_reduction_hi": program_model["churn_reduction_hi"],
            "or": program_model["or"],
            "cm_gap_90": gap_90,
            "cm_gap_90_lo": program_cm90["lo"],
            "cm_gap_90_hi": program_cm90["hi"],
            "cm_gap_365": gap_365,
            "cm_gap_365_lo": program_cm365["lo"],
            "cm_gap_365_hi": program_cm365["hi"],
            "q1_n": int(len(program_q1)),
            "eligible_churn": eligible_churn,
            "crude_cm_yes": float(program.loc[program["early"] == 1, "contribution_d31_90"].mean()),
            "crude_cm_no": float(program.loc[program["early"] == 0, "contribution_d31_90"].mean()),
        },
        "scenarios": scenarios,
        "break_even_credit_365": credit_be,
        "break_even_credit_90": credit_be_90,
        "break_even_reminder_365": reminder_be,
        "pilot": {
            "baseline_rebook": p_rebook,
            "target_lift": lift_target,
            "per_arm": per_arm,
            "weeks": weeks,
            "eligible_churn": eligible_churn,
            "churn_mde": churn_mde,
            "per_week": per_week,
        },
        "checks": {
            "overlap": float(checks.loc["primary_overlap", "flagged"]),
            "primary_n": float(checks.loc["primary_overlap", "n"]),
            "naive_n": float(checks.loc["naive_day30_contrast", "n"]),
            "naive_overlap": float(checks.loc["naive_day30_contrast", "flagged"]),
            "naive_churn_early": float(checks.loc["naive_day30_contrast", "rate_a"]),
            "naive_churn_not": float(checks.loc["naive_day30_contrast", "rate_b"]),
            "month1_completed": float(checks.loc["month1_status_trap", "rate_a"]),
            "month1_any_status": float(checks.loc["month1_status_trap", "rate_b"]),
        },
        "assumptions": {
            "message_cost": MESSAGE_COST,
            "redemption": REDEMPTION,
            "credit": CREDIT,
            "causal_share_base": 0.50,
        },
    }
