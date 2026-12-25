"""Check selected published results using the compiled market-regimes implementation."""

import itertools
import numpy as np
import xlrd
from inputs import public_file, cboe, node_measure, sha


def read_xls(path):
    book = xlrd.open_workbook(str(path))
    sheet = book.sheet_by_index(0)
    closes = {}
    for row in range(3, sheet.nrows):
        day, _, _, _, v = sheet.row_values(row)
        if not day and not v:  # Blank row separating 1999 and 2000.
            continue
        if isinstance(v, str):  # One Cboe cell contains close followed by change.
            assert v.strip() == "32.50  1.01"
            v = float(v.split()[0])
        day = xlrd.xldate_as_datetime(day, book.datemode).date().isoformat()
        assert day not in closes and v > 0
        closes[day] = v
    return closes


def whaley(vxo, vix):
    switch = "2003-09-22"
    # Use the coefficient published in footnote 9, and the threshold quoted on p. 102.
    series = {d: v * 0.9727 for d, v in vxo.items() if d < switch}
    series.update({d: v for d, v in vix.items() if switch <= d <= "2008-10-31"})
    print(
        "Whaley observations, empirical 95th percentile",
        len(series),
        np.percentile(list(series.values()), 95),
    )
    days = sorted(series)
    measurements = node_measure([series[d] for d in days], "implied")
    runs = []
    for high, run in itertools.groupby(
        zip(days, measurements), key=lambda pair: pair[1]["vixRunAbove3422"] > 0
    ):
        days = [day for day, _ in run]
        if high and len(days) > 20:
            runs.append((days[0], days[-1], len(days)))
    print("Whaley runs", runs)
    assert runs == [
        ("1987-10-16", "1987-12-22", 47),
        ("1988-01-08", "1988-02-08", 22),
        ("2002-08-28", "2002-10-31", 46),
        ("2008-09-26", "2008-10-31", 26),
    ]


def giot(vxo, oex):
    days = sorted(vxo.keys() & oex.keys())
    results = node_measure([vxo[d] for d in days], "implied")
    events = [
        i
        for i, t in enumerate(days)
        if "1994-08-01" <= t <= "2003-01-31" and results[i]["vixRecord504"] == 1
    ]
    print("Giot strict new highs", len(events), [days[i] for i in events])
    horizons = (1, 5, 20, 60)
    assert all(days[i + 60] <= "2003-01-31" for i in events)
    returns = np.array(
        [
            [100 * np.log(oex[days[i + h]] / oex[days[i]]) for h in horizons]
            for i in events
        ]
    )
    observed = returns.mean(axis=0)
    published = np.array([1.06, 2.85, 6.02, 10.65])
    print("Giot mean log returns in percent by horizon", horizons, observed)
    print("Difference in percentage points", observed - published)
    assert len(events) == 15 and np.max(abs(observed - published)) < 0.01


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O so replication checks are enabled")
    for name in ("vxoarchive.xls", "VIX.csv", "OEX.csv"):
        print(name, sha(public_file(name)))
    vxo = read_xls(public_file("vxoarchive.xls"))
    giot(vxo, cboe("OEX.csv", "OEX"))
    whaley(vxo, cboe("VIX.csv", "CLOSE"))
