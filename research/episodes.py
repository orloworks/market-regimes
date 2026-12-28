"""Descriptive timing, prospective duration estimates and executable round trips.

Calendar indices refer to closes. Unknown observations break episodes. No function
that reads a future exit supplies predictors to the strategy regressions.
"""

from dataclasses import dataclass
import numpy as np

DELAYS = (1, 2, 5)
HOLD = 5
FEE = 0.0003


@dataclass(frozen=True)
class Episode:
    start: int
    off: int | None
    left_censored: bool


def episodes(age):
    """First active close and first *observed* off close, in a potentially cut sample."""
    start = None
    for i, a in enumerate(age):
        if a > 0:
            if start is None:
                start = i
        elif start is not None:
            yield Episode(
                start, i if a == 0 else None, start == 0 or age[start - 1] != 0
            )
            start = None
    if start is not None:
        yield Episode(start, None, start == 0 or age[start - 1] != 0)


def continuation(age, delay=1, hold=HOLD, min_history=30):
    """At each active close, can we still hold through five more active intervals?

    Use resolved historical outcomes, grouped by the age known at their decision.
    Wait for the full horizon even after an early exit to avoid selective maturity.
    """
    horizon = delay + hold
    outcome = np.full(len(age), np.nan)
    if len(age) > horizon:
        # Consecutive ages ensure a restart inside the horizon cannot count as survival.
        active = age[:-horizon] > 0
        complete = np.lib.stride_tricks.sliding_window_view(
            np.isfinite(age), horizon + 1
        ).all(axis=1)
        target = np.where(
            active & complete, age[horizon:] == age[:-horizon] + horizon, np.nan
        )
        outcome[:-horizon] = target

    # Counts before t include completed labels ending on t. A uniform Beta prior
    # adds one pseudo-observation on each side for very young buckets.
    def estimate(mask):
        valid = mask & np.isfinite(outcome)
        counts = np.zeros(len(age), dtype=int)
        wins = np.zeros(len(age))
        if len(age) > horizon:
            counts[horizon:] = np.cumsum(valid[:-horizon])
            wins[horizon:] = np.cumsum((valid & (outcome == 1))[:-horizon])
        return np.where(counts >= min_history, (wins + 1) / (counts + 2), np.nan)

    pooled = estimate(age > 0)
    by_age = np.full(len(age), np.nan)
    buckets = np.digitize(age, [2, 6, 21])
    for b in range(4):
        mask = (age > 0) & (buckets == b)
        by_age[mask] = estimate(mask)[mask]
    pooled[~(age > 0)] = np.nan
    return outcome, pooled, by_age


def mean_or_none(values):
    return float(np.mean(values)) if len(values) else None


def timing(age):
    runs = list(episodes(age))
    complete = [r for r in runs if not r.left_censored and r.off is not None]
    lengths = np.array([r.off - r.start for r in complete], dtype=int)
    out = dict(
        observed=int(np.isfinite(age).sum()),
        active=int((age > 0).sum()),
        complete=len(complete),
        leftCensored=int(sum(r.left_censored for r in runs)),
        rightCensored=sum(r.off is None for r in runs),
        delays={},
    )
    for d in DELAYS:
        # For L on closes there are L-1 on-to-on intervals. The first d
        # intervals are already gone by the time a delayed order can fill.
        inside = np.maximum(0, lengths - 1 - d)
        out["delays"][d] = dict(
            medianRemaining=float(np.median(inside)) if len(inside) else None,
            atLeastOne=mean_or_none(inside >= 1),
            atLeastFive=mean_or_none(inside >= HOLD),
            totalRemaining=int(inside.sum()),
        )
    return out


def reference_capture(days, age, windows, delay=1):
    """Evaluation only. Map a dated target to changes from its first to last close."""
    # held[j] is the position from close j to j+1. No position before the first fill.
    held = np.full(len(age) - 1, np.nan)
    if len(held) > delay:
        held[delay:] = np.sign(age[: len(held) - delay])
    marked = np.zeros(len(held), bool)
    details = []
    for window in windows:
        if window["start"] < days[0] or window["end"] > days[-1]:
            continue
        a, b = (
            np.searchsorted(days, window["start"]),
            np.searchsorted(days, window["end"], side="right") - 1,
        )
        if b <= a:
            continue
        marked[a:b] = True
        sample = held[a:b]
        if not np.isfinite(sample).all():
            continue
        first = np.flatnonzero(sample > 0)
        entry = int(first[0]) if len(first) else None
        # If the position is still on at the reference end, count additional
        # intervals in that uninterrupted holding, with censoring made explicit.
        spill = 0
        if sample[-1] > 0:
            while b + spill < len(held) and held[b + spill] > 0:
                spill += 1
            if b + spill == len(held) or not np.isfinite(held[b + spill]):
                spill = None
        details.append(
            dict(
                start=days[a],
                end=days[b],
                intervals=int(b - a),
                entryLag=entry,
                held=int(sample.sum()),
                lateIntervals=spill,
            )
        )
    outside = held[~marked & np.isfinite(held)]
    return dict(windows=details, heldOutside=mean_or_none(outside))


def qualify(age, probability):
    """Wait for a prospective duration signal, then hold through the first off close."""
    accepted = np.zeros(len(age))
    holding = False
    for i, a in enumerate(age):
        if not a > 0:
            holding = False
            accepted[i] = a
        else:
            holding = holding or probability[i] >= 0.5
            accepted[i] = a if holding else 0
    return accepted


def trades(age, p, dates, fee=FEE):
    """Execute both changes at the next close, including orders that immediately reverse."""
    for r in episodes(age):
        if r.left_censored or r.off is None or r.off + 1 >= len(p):
            continue
        a, b = r.start + 1, r.off + 1
        # A one-close pulse enters on the off day and exits one close later.
        # The ex-post on-to-on part is NEVER used as a trading exit.
        inside_end = max(a, r.off - 1)
        yield dict(
            signal=dates[r.start],
            entry=dates[a],
            off=dates[r.off],
            exit=dates[b],
            remaining=inside_end - a,
            insideReturn=float(p[inside_end] / p[a] - 1),
            gross=float(p[b] / p[a] - 1),
            net=float((p[b] / p[a]) * (1 - fee) / (1 + fee) - 1),
        )


def exposure_test(age, p, fee=FEE, delay=1):
    """From each decision's delayed fill to the next fill. Match average deployed capital."""
    # Compare both directions with daily rebalanced fixed-weight comparators.
    # Use the common sample including any open final episode. Charge liquidation.
    if len(age) <= delay + 1 or not np.isfinite(age[: -delay - 1]).all():
        return None
    hold = (age[: -delay - 1] > 0).astype(float)
    ret = p[delay + 1 :] / p[delay:-1] - 1

    def path(w):
        # Solve wealth_after = wealth_before - fee * |target_after - drifted_value|.
        prev = np.r_[0, (w[:-1] * (1 + ret[:-1])) / (1 + w[:-1] * ret[:-1])]
        sign = np.sign(w - prev)
        factor = (1 + fee * sign * prev) / (1 + fee * sign * w)
        changes = factor * (1 + w * ret)
        changes[-1] -= factor[-1] * fee * w[-1] * (1 + ret[-1])
        wealth = np.r_[1, np.cumprod(changes)]
        return dict(
            cagr=float(wealth[-1] ** (252 / len(ret)) - 1),
            maxDrawdown=float((wealth / np.maximum.accumulate(wealth) - 1).min()),
        )

    return {
        name: dict(
            exposure=float(w.mean()),
            timed=path(w),
            fixed=path(np.full_like(w, w.mean())),
        )
        for name, w in (("holdWhenOn", hold), ("avoidWhenOn", 1 - hold))
    }
