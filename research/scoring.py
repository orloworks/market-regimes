"""Paired loss comparisons and a separate, fixed volatility-sizing experiment."""

import warnings
import numpy as np

SEED = 4921


def simulate(nav, entries, exits, vol, models, fee=0.0003):
    """Trade at the next close. Charge one-way costs on exposure changes, including entry and exit."""
    if not np.array_equal(exits[:-1], entries[1:]) or np.any(exits <= entries):
        raise ValueError("Sizing requires consecutive, nonoverlapping holdings")
    # Each matched fixed weight uses that model's ex-post average target only as a diagnostic.
    target = 0.15 / np.maximum(vol, 0.15)
    weights = np.column_stack(
        [
            np.ones(len(target)),
            target,
            np.broadcast_to(target.mean(axis=0), target.shape),
        ]
    )
    names = ["full", *models, *["fixed_" + m for m in models]]
    path = np.empty((exits[-1] - entries[0] + 1, len(names)))
    wealth = np.ones(len(names))
    risky = np.zeros_like(wealth)
    turnover = np.zeros_like(wealth)
    for a, b, w in zip(entries, exits, weights):
        # Solve W' = W - fee * |w W' - risky|, accounting for drift since the last entry.
        side = np.sign(w * wealth - risky)
        after = (wealth + side * fee * risky) / (1 + side * fee * w)
        turnover += np.abs(w * after - risky) / wealth
        risky = w * after
        cash = after - risky
        ratios = nav[a : b + 1, None] / nav[a]
        path[a - entries[0] : b - entries[0] + 1] = cash + ratios * risky
        risky = risky * ratios[-1]
        wealth = cash + risky
    turnover += risky / wealth
    path[-1] -= fee * risky
    # First and last trades are included in the corresponding holding returns.
    path[0] = 1
    r = np.diff(path, axis=0) / path[:-1]
    annual = 252 / len(r)
    stats = dict(
        meanTarget=weights.mean(axis=0),
        cagr=path[-1] ** annual - 1,
        realizedVol=r.std(axis=0, ddof=1) * np.sqrt(252),
        maxDrawdown=(path / np.maximum.accumulate(path, axis=0) - 1).min(axis=0),
        annualTurnover=annual * turnover,
    )
    return {
        name: {k: float(v[i]) for k, v in stats.items()} for i, name in enumerate(names)
    }


def gains(loss, reference=1):
    # loss dimensions: [draw,] strategy, model, target. Model 1 is controls.
    base = loss[..., reference : reference + 1, :]
    return 100 * (
        1 - np.divide(loss, base, out=np.full_like(loss, np.nan), where=base > 0)
    )


def bootstrap(curves, blocks, draws):
    # Share starts across every strategy, target and model. Missing weeks have zero weight.
    weeks = sorted(set(d for c in curves.values() for d in c["dates"]))
    n = len(weeks)
    indices = {d: i for i, d in enumerate(weeks)}
    panel = np.zeros((n, len(curves), *next(iter(curves.values()))["loss"].shape[1:]))
    for j, c in enumerate(curves.values()):
        panel[[indices[d] for d in c["dates"]], j] = c["loss"]
    observed = gains(panel.sum(axis=0))
    blocks = min(blocks, n)
    full, tail = divmod(n, blocks)
    prefix = np.cumsum(
        np.concatenate([np.zeros_like(panel[:1]), panel, panel[:blocks]]), axis=0
    )
    rng = np.random.default_rng(SEED)
    res = []
    for i in range(0, draws, 32):
        pos = rng.integers(n, size=(min(32, draws - i), full + 1))
        sums = (prefix[pos[:, :-1] + blocks] - prefix[pos[:, :-1]]).sum(axis=1)
        sums += prefix[pos[:, -1] + tail] - prefix[pos[:, -1]]
        res.append(gains(sums))
    return observed, np.concatenate(res)


def number(x):
    return float(x) if np.isfinite(x) else None


def interval(draws):
    finite = draws[np.isfinite(draws)]
    if len(finite) < max(1, 0.95 * len(draws)):
        return None
    return np.percentile(finite, [2.5, 97.5]).tolist()


def summarize(curves, models, targets, blocks, draws):
    observed, samples = bootstrap(curves, blocks, draws)
    # A joint descriptive band across strategies and feature groups for the primary target.
    # Center each bootstrap series and scale by its bootstrap SD before taking the maximum.
    primary = samples[:, :, 2:, 0]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        sd = np.nanstd(primary, axis=0, ddof=1)
    eligible = (sd > 1e-10) & (np.isfinite(primary).mean(axis=0) >= 0.95)
    critical = None
    if eligible.any():
        errors = (primary[:, eligible] - observed[:, 2:, 0][eligible]) / sd[eligible]
        complete = np.isfinite(errors).all(axis=1)
        if complete.mean() >= 0.95:
            critical = float(np.percentile(np.abs(errors[complete]).max(axis=1), 95))
    result = {
        "seed": SEED,
        "jointReturnCritical": critical,
        "summary": {},
        "strategies": {},
    }
    for k, m in enumerate(models):
        if m == "controls":
            continue
        result["summary"][m] = {}
        for h, t in enumerate(targets):
            val = observed[:, k, h]
            ok = np.isfinite(val)
            replicates = samples[:, ok, k, h]
            # Require the same set of strategies in each median.
            medians = np.median(replicates, axis=1) if ok.any() else np.array([])
            result["summary"][m][t] = dict(
                median=float(np.median(val[ok])) if ok.any() else None,
                improved=int((val > 0).sum()),
                defined=int(ok.sum()),
                interval=interval(medians),
            )
    for j, (key, c) in enumerate(curves.items()):
        split = len(c["dates"]) // 2
        half = [
            gains(loss.sum(axis=0)) for loss in (c["loss"][:split], c["loss"][split:])
        ]
        absolute = gains(np.sqrt(c["loss"]).sum(axis=0))
        versus_mean = gains(c["loss"].sum(axis=0), reference=0)
        scores = {}
        for k, m in enumerate(models):
            scores[m] = {}
            for h, t in enumerate(targets):
                score = observed[j, k, h]
                row = dict(
                    gain=number(score),
                    gainVsMean=number(versus_mean[k, h]),
                    absoluteGain=number(absolute[k, h]),
                    interval=interval(samples[:, j, k, h]),
                    halves=[number(part[k, h]) for part in half],
                    mse=float(c["loss"][:, k, h].mean()),
                )
                if h == 0 and k >= 2 and critical is not None and eligible[j, k - 2]:
                    width = critical * sd[j, k - 2]
                    row["jointInterval"] = [float(score - width), float(score + width)]
                if t == "breach":
                    prob = c["pred"][:, k, h]
                    row["calibration"] = []
                    for low, high in [
                        (0, 0.01),
                        (0.01, 0.05),
                        (0.05, 0.1),
                        (0.1, 1.01),
                    ]:
                        sel = (prob >= low) & (prob < high)
                        if sel.any():
                            row["calibration"].append(
                                dict(
                                    lower=low,
                                    n=int(sel.sum()),
                                    forecast=float(prob[sel].mean()),
                                    actual=float(c["out"][sel, h].mean()),
                                )
                            )
                scores[m][t] = row
        result["strategies"][key] = dict(**c["meta"], scores=scores)
    return result
