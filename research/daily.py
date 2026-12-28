"""Daily conditional forecast comparisons for individual states on common active dates."""

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from evaluate import PENALTY
from scoring import interval, number, SEED

MIN_TRAIN = 504
MIN_DAYS = 100
MIN_EPISODES = 20
BLOCK = 63
TARGETS = ("return", "absoluteMove")


def controls(p, spy, tlt):
    """The same three strategy and four benchmark inputs as the weekly experiment."""

    def recent(a):
        return sliding_window_view(np.diff(a) / a[:-1], 21)

    def high_gap(a, n):
        return a[n - 1 :] / sliding_window_view(a, n).max(axis=1) - 1

    x = np.full((len(p), 7), np.nan)
    x[21:, 0] = p[21:] / p[:-21] - 1
    x[21:, 1] = recent(p).std(axis=1, ddof=1)
    x[62:, 2] = high_gap(p, 63)
    x[21:, 3] = recent(spy).std(axis=1, ddof=1)
    x[251:, 4] = high_gap(spy, 252)
    x[63:, 5] = spy[63:] / spy[:-63] - 1
    r, b = recent(spy), recent(tlt)
    r = r - r.mean(axis=1, keepdims=True)
    b = b - b.mean(axis=1, keepdims=True)
    with np.errstate(invalid="ignore"):
        x[21:, 6] = (r * b).sum(axis=1) / np.sqrt(
            (r * r).sum(axis=1) * (b * b).sum(axis=1)
        )
    return x


def ridge_forecasts(x, on, y, test, n):
    """Fit controls once and add each binary state separately via the Schur complement.

    Row j uses only rows [:n[j]]. Center and scale on those rows. Working with
    covariances in original units makes the ridge penalty lambda * column variance.
    """

    def avg(z):
        return np.cumsum(z, axis=0)[n - 1] / n.reshape((-1,) + (1,) * (z.ndim - 1))

    def cov(a, b, ma, mb):
        return avg(a[:, :, None] * b[:, None, :]) - ma[:, :, None] * mb[:, None, :]

    mx, mb, my = avg(x), avg(on), avg(y)
    g = cov(x, x, mx, mx)
    diag = np.arange(x.shape[1])
    var = g[:, diag, diag]
    g[:, diag, diag] += PENALTY * np.where(var > 1e-20, var, 1)
    xy = cov(x, y, mx, my)
    xb = cov(x, on, mx, mb)
    by = cov(on, y, mb, my)
    fit = np.linalg.solve(g, np.concatenate([xy, xb], axis=2))
    beta, q = fit[:, :, : y.shape[1]], fit[:, :, y.shape[1] :]
    dx = x[test] - mx
    baseline = my + np.einsum("ni,nij->nj", dx, beta)
    residual = on[test] - mb - np.einsum("ni,nik->nk", dx, q)
    denom = (1 + PENALTY) * mb * (1 - mb) - (xb * q).sum(axis=1)
    weight = np.divide(residual, denom, out=np.zeros_like(denom), where=denom > 1e-14)
    extra = by - np.einsum("nik,nij->nkj", xb, beta)
    augmented = baseline[:, None, :] + weight[:, :, None] * extra
    # In the multi-target studies column two is move size or drawdown.
    if y.shape[1] > 1:
        baseline[:, 1] = np.maximum(0, baseline[:, 1])
        augmented[:, :, 1] = np.maximum(0, augmented[:, :, 1])
    return my, baseline, augmented


def predictions(prices, x, ages, delay, min_train=MIN_TRAIN, common_delay=None):
    """Group states with identical availability. Never turn a missing reading into off."""
    available = np.isfinite(x).all(axis=1)
    # Reserve the same test calendar for every execution delay. Estimation
    # still uses every outcome that has matured at that delay.
    common_delay = max(delay, common_delay or delay)
    available[-common_delay - 1 :] = False
    groups = {}
    for name, age in ages.items():
        mask = available & np.isfinite(age)
        groups.setdefault(mask.tobytes(), []).append(name)
    for mask, names in groups.items():
        t = np.flatnonzero(np.frombuffer(mask, dtype=bool))
        completed = np.searchsorted(t + delay + 1, t, side="right")
        ready = np.searchsorted(t + common_delay + 1, t, side="right")
        test = np.flatnonzero(ready >= min_train)
        if not len(test):
            continue
        r = prices[t + delay + 1] / prices[t + delay] - 1
        y = np.column_stack([r, abs(r)])
        on = np.column_stack([ages[name][t] > 0 for name in names]).astype(float)
        mean, base, model = ridge_forecasts(x[t], on, y, test, completed[test])
        for j, name in enumerate(names):
            yield name, t[test], completed[test], y[test], mean, base, model[:, j]


def gain(base, model):
    """Percentage reduction in squared error on identical decision rows."""
    a = base.sum()
    return float(100 * (1 - model.sum() / a)) if a > 0 else None


def compare(t, age, actual, mean, base, model, edited, mask):
    """Condition only on information available at t, never on remaining duration."""
    days = t[mask]
    # Count distinct starts conservatively. A left-censored run is not a start.
    start = days - age[days].astype(int) + 1
    distinct = np.unique(start[(start >= t[0]) & (start > 0)])
    n_runs = int((age[distinct - 1] == 0).sum())
    row = dict(
        days=len(days),
        starts=n_runs,
        postEditDays=int((days > edited).sum()) if edited is not None else None,
    )
    base_loss = (actual[mask] - base[mask]) ** 2
    model_loss = (actual[mask] - model[mask]) ** 2
    mean_loss = (actual[mask] - mean[mask]) ** 2
    # Split on the full strategy test calendar, not on the number of active dates.
    early = days < t[len(t) // 2]
    # Sensitivity to the single run contributing the most squared-error savings.
    # Only a diagnostic. It does not change the fit or the evidence screen.
    _, run = np.unique(start, return_inverse=True)
    for j, key in enumerate(TARGETS):
        b, m = base_loss[:, j], model_loss[:, j]
        keep = (
            run != np.bincount(run, weights=b - m).argmax()
            if len(run)
            else np.zeros(0, bool)
        )
        row[key] = dict(
            gain=gain(b, m),
            vsMean=gain(mean_loss[:, j], m),
            withoutBestRun=gain(b[keep], m[keep]),
            afterEdit=(
                gain(b[days > edited], m[days > edited]) if edited is not None else None
            ),
            halves=[gain(b[sel], m[sel]) for sel in (early, ~early)],
            mse=float(m.mean()) if len(m) else None,
            controlMse=float(b.mean()) if len(b) else None,
        )
    return row, days, np.stack([base_loss, model_loss], axis=-1)


def attribution(row, days, age, loss):
    """Decompose the full gain after scoring. No trades or predictions depend on this partition."""
    end = age[days + 2]
    entry = age[days + 1]
    known = np.isfinite(entry) & np.isfinite(end)
    same = entry == age[days] + 1
    parts = {
        "inside": known & same & (end == entry + 1),
        "exit": known & same & (end != entry + 1),
        "after": known & ~same,
        "unknown": ~known,
    }
    row["attribution"] = {}
    for key, sel in parts.items():
        out = {"days": int(sel.sum())}
        for j, target in enumerate(TARGETS):
            b, m = loss[:, j].T
            out[target] = (
                float(100 * (b[sel] - m[sel]).sum() / b.sum()) if b.sum() > 0 else None
            )
        row["attribution"][key] = out


def assess(cases, n_sessions, draws=2000, block=BLOCK):
    """Paired circular blocks, shared across strategies, targets and conditioning sets.

    Each case contains the mutable target report, calendar indices, and two
    columns of squared errors. Only adequately observed comparisons enter the family.
    """
    if not cases:
        return None
    rng = np.random.default_rng(SEED)
    first = min(t[0] for _, t, _ in cases)
    n = n_sessions - first
    block = min(block, n)
    full, tail = divmod(n, block)
    starts = rng.integers(0, n, size=(draws, full + 1))
    max_error = np.zeros(draws)
    usable = np.ones(draws, dtype=bool)
    scales = []
    for report, days, loss in cases:
        panel = np.zeros((n, 2))
        panel[days - first] = loss
        prefix = np.cumsum(np.vstack([np.zeros((1, 2)), panel, panel[:block]]), axis=0)
        totals = (prefix[starts[:, :-1] + block] - prefix[starts[:, :-1]]).sum(axis=1)
        totals += prefix[starts[:, -1] + tail] - prefix[starts[:, -1]]
        valid = totals[:, 0] > 0
        estimates = np.full(draws, np.nan)
        estimates[valid] = 100 * (1 - totals[valid, 1] / totals[valid, 0])
        report["interval"] = interval(estimates)
        if report["interval"] is None:
            continue
        sd = np.nanstd(estimates, ddof=1)
        if sd < 1e-9:
            continue
        scales.append((report, sd))
        usable &= valid
        max_error[valid] = np.maximum(
            max_error[valid], abs(estimates[valid] - report["gain"]) / sd
        )
    if not scales or usable.mean() < 0.95:
        return None
    critical = float(np.percentile(max_error[usable], 95))
    for report, sd in scales:
        width = critical * sd
        report["jointInterval"] = [
            number(report["gain"] - width),
            number(report["gain"] + width),
        ]
    return critical


def status(row):
    """Exploratory evidence levels. A positive point estimate alone is insufficient."""
    if not row.get("interval"):
        return "insufficient"
    if not all(
        v is not None and v > 0 for v in [row["vsMean"], *row["halves"], row["delay2"]]
    ):
        return "descriptive"
    if row.get("jointInterval", [0])[0] > 0 and row["interval"][0] > 0:
        return "supported"
    return "candidate" if row["interval"][0] > 0 else "descriptive"
