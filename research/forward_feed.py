"""End-of-day inputs for the local forward study. No broker or trading calls."""

import json
import math
import time
from datetime import date, datetime, timedelta
from http.client import IncompleteRead
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from evaluate import EPOCH

NY = ZoneInfo("America/New_York")
START = "2002-07-30"
COMPOSER = {
    "capital": 100_000,
    "slippage_percent": 0.0003,
    "apply_reg_fee": True,
    "apply_taf_fee": True,
    "apply_subscription": "none",
    "spread_markup": 0,
    "benchmark_symphonies": [],
    "benchmark_tickers": [],
    "start_date": "2000-01-01",
}


def session_dates(now):
    """Only the most recent session, from an hour after close until the next open."""
    import exchange_calendars as xc

    today = now.astimezone(NY).date()
    cal = xc.get_calendar(
        "XNYS", start="2002-01-01", end=str(today + timedelta(days=31))
    )
    last = cal.date_to_session(str(today), direction="previous")
    if now < cal.session_close(last) + timedelta(hours=1):
        last = cal.previous_session(last)
    next_open = cal.session_open(cal.next_session(last))
    if now >= next_open:
        return None
    dates = cal.sessions_in_range(START, last).strftime("%Y-%m-%d").tolist()
    return dates, next_open.to_pydatetime()


def download(url, body=None):
    payload = json.dumps(body).encode() if body is not None else None
    request = Request(
        url,
        data=payload,
        headers={
            "User-Agent": "Mozilla/5.0 (market-regimes)",
            "Content-Type": "application/json",
        },
    )
    # Both public calls are read-only, including Composer's simulation POST.
    for attempt in range(3):
        try:
            with urlopen(request, timeout=120) as response:
                return json.load(response)
        except HTTPError as error:
            if attempt == 2 or error.code not in (408, 429, 500, 502, 503, 504):
                raise
        except (URLError, TimeoutError, ConnectionError, IncompleteRead):
            if attempt == 2:
                raise
        time.sleep(5 * 2**attempt)


def market_prices(symbol, dates):
    # Epoch times bound [first session, day after last session) in UTC.
    end = (date.fromisoformat(dates[-1]) - EPOCH).days * 86400 + 86400
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
        f"?period1=1027987200&period2={end}&interval=1d&includeAdjustedClose=true"
    )
    chart = download(url)["chart"]["result"][0]
    if chart["meta"]["symbol"] != symbol:
        raise ValueError(f"Unexpected Yahoo symbol for {symbol}")
    sessions = [
        datetime.fromtimestamp(t, NY).date().isoformat() for t in chart["timestamp"]
    ]
    closes = chart["indicators"]["adjclose"][0]["adjclose"]
    if len(sessions) != len(set(sessions)):
        raise ValueError(f"Duplicate session for {symbol}")
    return dict(zip(sessions, closes, strict=True))


def backtest(score, day):
    # Replay the original public Composer definition, never the mutable live ID.
    body = {
        **COMPOSER,
        "end_date": day,
        "symphony": {
            "raw_value": score,
            "encoding_type": "json",
            "encoded_value": json.dumps(score),
        },
    }
    result = download(
        "https://backtest-api.composer.trade/api/v1/public/backtest", body
    )
    if set(result["dvm_capital"]) != {score["id"]}:
        raise ValueError("Unexpected Composer strategy ID")
    nav = result["dvm_capital"][score["id"]]
    return {(EPOCH + timedelta(days=int(k))).isoformat(): v for k, v in nav.items()}


def validate(values, dates, name, market=False):
    """Require contiguous sessions, including the decision close. Never forward-fill NAVs."""
    if not values or max(values) != dates[-1]:
        raise ValueError(f"{name}: missing or stale final close for {dates[-1]}")
    first = 0 if market else dates.index(min(values))
    if sorted(values) != dates[first:]:
        raise ValueError(f"{name}: session calendar mismatch")
    if any(
        type(v) not in (float, int) or not math.isfinite(v) or v <= 0
        for v in values.values()
    ):
        raise ValueError(f"{name}: invalid price or capital")
    return [values[d] for d in dates[first:]]


def collect(dates, scores):
    result = {}
    for ticker in ("SPY", "TLT"):
        result[ticker] = validate(
            market_prices(ticker, dates), dates, ticker, market=True
        )
    for name, score in scores.items():
        time.sleep(1)
        result[name] = validate(backtest(score, dates[-1]), dates, name)
    return result


def append_marks(history, raw, added):
    """Chain each new interval from adjacent marks of the same vintage.

    Future vendor corrections must not rewrite the history used by a previous
    prediction or appear as artificial returns at the splice.
    """
    if added <= 0 or (history and history.keys() != raw.keys()):
        raise ValueError("Expected later marks for the same cohort")
    updated = {}
    for name, values in raw.items():
        if name not in history:
            updated[name] = values
            continue
        if len(values) != len(history[name]) + added:
            raise ValueError(f"{name}: historical calendar or inception changed")
        anchor = values[-added - 1]
        scale = history[name][-1] / anchor
        updated[name] = history[name] + [scale * v for v in values[-added:]]
    return updated
