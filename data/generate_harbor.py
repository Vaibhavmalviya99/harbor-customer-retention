"""Generate a deterministic synthetic marketplace for Harbor.

Harbor is a fictional multi-city home-services marketplace. The generator
encodes a few mechanisms an analyst can recover from the tables alone:

- A second completed booking soon after the first raises later booking
  intensity (habit), separate from the customer's latent intent.
- Latent intent also drives activation, early repeat, payment choice, and
  later bookings, so crude comparisons are confounded.
- Phoenix has thinner supply: slower first bookings and more cancellations.
- Pay-later and first-booking promos look harmful mostly because of who
  selects into them.
- Device has no effect.

Nothing here is an analysis result. Conclusions belong in the SQL outputs.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 7
N_USERS = 48_000
SIGNUP_START = date(2024, 1, 1)
LAST_OBSERVABLE = date(2025, 3, 31)
SNAPSHOT = date(2025, 4, 1)
TAKE_RATE = 0.18

CHANNELS = ("organic", "referral", "paid_search", "paid_social", "partner")
CHANNEL_P = np.array([0.28, 0.16, 0.22, 0.22, 0.12])
CHANNEL_INTENT = {
    "organic": 0.35,
    "referral": 0.95,
    "paid_search": 0.10,
    "paid_social": -0.70,
    "partner": -0.05,
}

CITIES = (
    "Austin",
    "Atlanta",
    "Boston",
    "Chicago",
    "Denver",
    "Miami",
    "Phoenix",
    "Seattle",
)
CITY_P = np.array([0.14, 0.12, 0.11, 0.16, 0.11, 0.12, 0.11, 0.13])
# Higher means faster matches and fewer failed jobs. Phoenix is the thin market.
CITY_SUPPLY = {
    "Austin": 0.30,
    "Atlanta": 0.05,
    "Boston": 0.25,
    "Chicago": 0.10,
    "Denver": 0.20,
    "Miami": -0.15,
    "Phoenix": -0.85,
    "Seattle": 0.40,
}

CATEGORIES = ("cleaning", "beauty", "tutoring", "handyman", "appliance")
# Monthly completed-booking intensity at average intent, before habit.
CATEGORY_BASE = {
    "cleaning": 0.62,
    "beauty": 0.40,
    "tutoring": 0.50,
    "handyman": 0.20,
    "appliance": 0.11,
}
CATEGORY_HABIT_LOGIT = {
    "cleaning": 0.35,
    "beauty": 0.10,
    "tutoring": 0.25,
    "handyman": -0.45,
    "appliance": -0.70,
}
CATEGORY_PRICE = {
    "cleaning": (118.0, 22.0),
    "beauty": (84.0, 16.0),
    "tutoring": (68.0, 12.0),
    "handyman": (165.0, 38.0),
    "appliance": (210.0, 48.0),
}

DEVICES = ("ios", "android", "web")
DEVICE_P = np.array([0.46, 0.38, 0.16])
PAYMENTS = ("card", "apple_pay", "wallet", "pay_later")


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -20, 20)))


def _choice(rng: np.random.Generator, labels: tuple[str, ...], p: np.ndarray, n: int) -> np.ndarray:
    idx = rng.choice(len(labels), size=n, p=p)
    return np.array(labels, dtype=object)[idx]


def _prices(rng: np.random.Generator, categories: np.ndarray) -> np.ndarray:
    out = np.empty(len(categories))
    for cat, (mu, sd) in CATEGORY_PRICE.items():
        mask = categories == cat
        draw = rng.normal(mu, sd, int(mask.sum()))
        out[mask] = np.clip(draw, mu * 0.55, mu * 2.1)
    return np.round(out, 2)


def _payment(rng: np.random.Generator, intent: np.ndarray) -> np.ndarray:
    """Pay-later is selected by lower-intent customers. That is the confound."""
    # logits vs card: apple_pay, wallet, pay_later
    apple = -0.55 + 0.25 * intent
    wallet = -1.05 + 0.55 * intent
    later = -0.85 - 0.75 * intent
    raw = np.column_stack([np.zeros(len(intent)), apple, wallet, later])
    raw -= raw.max(axis=1, keepdims=True)
    exp = np.exp(raw)
    prob = exp / exp.sum(axis=1, keepdims=True)
    draws = np.array([rng.choice(len(PAYMENTS), p=prob[i]) for i in range(len(intent))])
    return np.array(PAYMENTS, dtype=object)[draws]


def _category(rng: np.random.Generator, intent: np.ndarray) -> np.ndarray:
    # Slight tilt: higher intent toward cleaning and tutoring.
    base = np.array([0.34, 0.22, 0.16, 0.18, 0.10])
    tilt = np.column_stack(
        [
            0.06 * intent,
            0.01 * intent,
            0.05 * intent,
            -0.04 * intent,
            -0.03 * intent,
        ]
    )
    raw = np.log(base) + tilt
    raw -= raw.max(axis=1, keepdims=True)
    exp = np.exp(raw)
    prob = exp / exp.sum(axis=1, keepdims=True)
    cdf = np.cumsum(prob, axis=1)
    u = rng.random(len(intent))
    idx = (u[:, None] > cdf).sum(axis=1)
    idx = np.clip(idx, 0, len(CATEGORIES) - 1)
    return np.array(CATEGORIES, dtype=object)[idx]


def _promo(rng: np.random.Generator, channel: np.ndarray, first_only: np.ndarray) -> np.ndarray:
    """Harbor-funded first-order credit. Paid social gets more of it. No behavior effect."""
    promo = np.zeros(len(channel))
    is_first = first_only
    social = is_first & (channel == "paid_social")
    other = is_first & ~social
    social_take = rng.random(social.sum()) < 0.40
    other_take = rng.random(other.sum()) < 0.08
    promo[np.flatnonzero(social)[social_take]] = 20.0
    promo[np.flatnonzero(other)[other_take]] = 10.0
    return promo


def generate(root: Path, seed: int = SEED) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    n = N_USERS

    # 2024 is a leap year: 366 signup days.
    signup_offset = rng.integers(0, 366, n)
    signup_dates = np.array([SIGNUP_START + timedelta(days=int(d)) for d in signup_offset])
    obs_days = np.array([(LAST_OBSERVABLE - d).days for d in signup_dates])

    channel = _choice(rng, CHANNELS, CHANNEL_P, n)
    city = _choice(rng, CITIES, CITY_P, n)
    device = _choice(rng, DEVICES, DEVICE_P, n)

    intent = np.array([CHANNEL_INTENT[c] for c in channel], dtype=float)
    supply = np.array([CITY_SUPPLY[c] for c in city], dtype=float)
    intent = intent + 0.30 * supply + rng.normal(0, 0.82, n)

    users = pd.DataFrame(
        {
            "user_id": [f"U{i:06d}" for i in range(1, n + 1)],
            "signup_date": signup_dates,
            "city": city,
            "acquisition_channel": channel,
            "signup_device": device,
        }
    )

    # --- activation attempt ---
    p_attempt = _sigmoid(-0.05 + 1.05 * intent + 0.35 * supply)
    attempt = rng.random(n) < p_attempt

    mu_day = 1.05 - 0.22 * intent - 0.62 * supply
    raw_day = rng.lognormal(np.clip(mu_day, -0.2, 2.4), 0.48)
    first_day = np.clip(np.rint(raw_day), 0, 75).astype(int)

    p_complete = _sigmoid(1.55 + 1.05 * supply + 0.08 * intent)
    completed_first = attempt & (rng.random(n) < p_complete)
    # Failed attempts still leave a cancelled or no-show row.
    failed = attempt & ~completed_first
    no_show = failed & (rng.random(n) < 0.30)

    activated = completed_first & (first_day <= 30)
    # Habit is only defined for people who actually got a first completed job in 30 days.
    cat = _category(rng, intent)
    cat_logit = np.array([CATEGORY_HABIT_LOGIT[c] for c in cat])
    # Intercept is low on purpose. Activation already selects higher intent,
    # and a marketplace where most customers rebook inside two weeks is not credible.
    p_habit = _sigmoid(-1.20 + 0.62 * intent + cat_logit + 0.12 * supply)
    habit = activated & (rng.random(n) < p_habit)
    gap = rng.integers(2, 15, n)  # 2..14 days after the first completed job
    second_day = first_day + gap

    booking_rows: list[dict] = []

    def add_booking(i: int, day: int, status: str, category: str, payment: str, is_first_completed_slot: bool) -> None:
        if day < 0 or day > int(obs_days[i]):
            return
        booking_rows.append(
            {
                "user_index": i,
                "day": int(day),
                "status": status,
                "category": category,
                "payment_method": payment,
                "first_slot": is_first_completed_slot,
            }
        )

    pay = _payment(rng, intent)

    for i in np.flatnonzero(attempt):
        status = "completed" if completed_first[i] else ("no_show" if no_show[i] else "cancelled")
        add_booking(i, int(first_day[i]), status, cat[i], pay[i], status == "completed")

    for i in np.flatnonzero(habit):
        # The habit booking is completed by construction. It can fall past the
        # observation window for almost nobody in 2024, but the guard is there.
        add_booking(i, int(second_day[i]), "completed", cat[i], pay[i], False)

    # Extra completed bookings. Latent habit raises intensity after day 30.
    # A small day-0-30 residual lets some non-habit users repeat early by chance.
    act_idx = np.flatnonzero(activated)
    base_month = np.array([CATEGORY_BASE[c] for c in cat])
    intensity = base_month * np.exp(0.32 * intent) * np.exp(0.18 * supply)

    def explode(indexes: np.ndarray, lam: np.ndarray, day_lo: np.ndarray, day_hi: np.ndarray) -> None:
        lam = np.clip(lam, 0, None)
        counts = rng.poisson(lam)
        if counts.sum() == 0:
            return
        rep = np.repeat(indexes, counts)
        lo = np.repeat(day_lo, counts)
        hi = np.repeat(day_hi, counts)
        # inclusive span
        span = np.maximum(hi - lo + 1, 1)
        draw = lo + (rng.random(len(rep)) * span).astype(int)
        draw = np.minimum(draw, hi)
        cats = cat[rep]
        pays = pay[rep]
        for i, day, category, payment in zip(rep, draw, cats, pays):
            add_booking(int(i), int(day), "completed", category, payment, False)

    # Residual inside the first 30 days, strictly after the first completed day
    # so we don't pile onto the same timestamp as often.
    lo0 = np.minimum(first_day[act_idx] + 1, 30)
    hi0 = np.minimum(obs_days[act_idx], 30)
    valid0 = hi0 >= lo0
    lam0 = 0.07 * np.exp(0.15 * intent[act_idx]) * np.where(habit[act_idx], 1.10, 1.0)
    explode(act_idx[valid0], lam0[valid0], lo0[valid0], hi0[valid0])

    # Follow-on jobs start at tenure day 31, so they cannot leak into the
    # early-repeat label or into the day-0-30 activation count. Each later
    # 30-day bucket decays, which is what produces a falling cohort curve.
    # The habit multiplier is the structural effect later SQL has to separate
    # from intent. It is not applied inside the first 30 days.
    if len(act_idx):
        last_day = int(obs_days[act_idx].max())
        for k, start in enumerate(range(31, last_day + 1, 30)):
            lo = np.full(len(act_idx), start)
            hi = np.minimum(obs_days[act_idx], start + 29)
            valid = hi >= lo
            decay = float(np.exp(-0.055 * k))
            span = np.clip((hi - lo + 1) / 30.0, 0, 1)
            lam = intensity[act_idx] * decay * span * np.where(habit[act_idx], 2.15, 1.0)
            explode(act_idx[valid], lam[valid], lo[valid], hi[valid])

    # Rare path: first completed job lands after day 30. They missed the
    # activation window, but later jobs still happen at a lower rate.
    late = np.flatnonzero(completed_first & (first_day > 30))
    if len(late):
        last_day = int(obs_days[late].max())
        for start in range(int(first_day[late].min()) + 15, last_day + 1, 30):
            lo = np.maximum(first_day[late] + 15, start)
            hi = np.minimum(obs_days[late], start + 29)
            valid = hi >= lo
            span = np.clip((hi - lo + 1) / 30.0, 0, 1)
            lam = intensity[late] * 0.65 * span
            explode(late[valid], lam[valid], lo[valid], hi[valid])

    bookings = pd.DataFrame(booking_rows)
    if bookings.empty:
        raise RuntimeError("Generator produced zero bookings. Check parameters.")

    # Stable ordering so booking ids and "nth booking" are deterministic.
    bookings.sort_values(["user_index", "day", "status", "category"], inplace=True)
    bookings.reset_index(drop=True, inplace=True)

    user_channel = channel[bookings["user_index"].to_numpy()]
    # Promo only on the earliest completed booking for that user.
    completed_mask = bookings["status"].eq("completed").to_numpy()
    first_completed = np.zeros(len(bookings), dtype=bool)
    seen: set[int] = set()
    for row_i, (user_i, is_completed) in enumerate(zip(bookings["user_index"], completed_mask)):
        if is_completed and int(user_i) not in seen:
            first_completed[row_i] = True
            seen.add(int(user_i))
    promo = _promo(rng, user_channel, first_completed)

    list_amount = _prices(rng, bookings["category"].to_numpy())
    # Cancelled jobs have a price quote but no take.
    gross = np.round(np.maximum(list_amount - promo, 0), 2)
    took = bookings["status"].eq("completed").to_numpy()
    take = np.where(took, np.round(TAKE_RATE * gross, 2), 0.0)
    # Harbor funds the promo only when the job actually completes.
    contribution = np.where(took, np.round(take - promo, 2), 0.0)

    service_dates = [
        signup_dates[int(i)] + timedelta(days=int(day))
        for i, day in zip(bookings["user_index"], bookings["day"])
    ]
    created_offsets = rng.integers(0, 5, len(bookings))
    created_dates = [
        service - timedelta(days=int(min(off, (service - signup_dates[int(i)]).days)))
        for service, off, i in zip(service_dates, created_offsets, bookings["user_index"])
    ]

    bookings_out = pd.DataFrame(
        {
            "booking_id": [f"B{i:07d}" for i in range(1, len(bookings) + 1)],
            "user_id": users["user_id"].to_numpy()[bookings["user_index"].to_numpy()],
            "created_date": created_dates,
            "service_date": service_dates,
            "status": bookings["status"].to_numpy(),
            "city": city[bookings["user_index"].to_numpy()],
            "category": bookings["category"].to_numpy(),
            "payment_method": bookings["payment_method"].to_numpy(),
            "list_amount": list_amount,
            "promo_amount": promo,
            "gross_amount": gross,
            "take_amount": take,
            "contribution_amount": contribution,
        }
    )

    raw = root / "data" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    users.to_parquet(raw / "users.parquet", index=False)
    bookings_out.to_parquet(raw / "bookings.parquet", index=False)
    users.to_csv(raw / "users.csv", index=False)
    bookings_out.to_csv(raw / "bookings.csv", index=False)
    return users, bookings_out


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    users, bookings = generate(root)
    print(f"users={len(users):,} bookings={len(bookings):,}")
    print(bookings["status"].value_counts().to_string())
