# services.py
import yfinance as yf
import pandas as pd
import numpy as np


def _to_float(x):
    """
    Safely convert various pandas/numpy objects (Series, scalars, etc.) to a single float.
    This is especially important for symbols like ^NSEI, ^BSESN where Yahoo can return
    Series or unusual index structures.
    """
    if x is None:
        return np.nan

    try:
        if isinstance(x, pd.Series):
            if len(x) == 0:
                return np.nan
            return _to_float(x.iloc[-1])
        if isinstance(x, pd.DataFrame):
            if "Close" in x.columns:
                s = x["Close"].dropna()
                if len(s) == 0:
                    return np.nan
                return _to_float(s.iloc[-1])
    except Exception:
        pass

    if hasattr(x, "item"):
        try:
            return float(x.item())
        except Exception:
            pass

    if isinstance(x, (list, tuple)):
        if len(x) == 0:
            return np.nan
        return _to_float(x[-1])

    try:
        return float(x)
    except Exception:
        return np.nan


def _classify_single_trend(price, ma_value, label, tolerance=0.01):
    """
    Helper: classify trend relative to a moving average.

    tolerance = 0.01 → 1% band counted as sideways.
    """
    if np.isnan(ma_value) or np.isnan(price):
        return "unknown", f"Not enough data for {label}"

    upper = ma_value * (1 + tolerance)
    lower = ma_value * (1 - tolerance)

    if price > upper:
        return "up", f"Price is clearly above {label}"
    elif price < lower:
        return "down", f"Price is clearly below {label}"
    else:
        return "sideways", f"Price is close to {label} (sideways)"


def get_trend_for_symbol(symbol: str, period: str = "1y") -> dict:
    """
    Downloads recent price data for `symbol` and returns a structured trend signal.

    We analyse:
    - Short term:  20-day MA
    - Mid term:    50-day MA
    - Long term:  200-day MA
    """
    try:
        data = yf.download(symbol, period=period, interval="1d", progress=False)
    except Exception as e:
        return {
            "symbol": symbol,
            "price": None,
            "ma20": None,
            "ma50": None,
            "ma200": None,
            "short_trend": "unknown",
            "mid_trend": "unknown",
            "long_trend": "unknown",
            "signal": "unknown",
            "trend": "unknown",
            "comment": f"Error downloading data: {e}",
        }

    if data.empty:
        return {
            "symbol": symbol,
            "price": None,
            "ma20": None,
            "ma50": None,
            "ma200": None,
            "short_trend": "unknown",
            "mid_trend": "unknown",
            "long_trend": "unknown",
            "signal": "unknown",
            "trend": "unknown",
            "comment": "No price data available",
        }

    if "Close" not in data.columns:
        return {
            "symbol": symbol,
            "price": None,
            "ma20": None,
            "ma50": None,
            "ma200": None,
            "short_trend": "unknown",
            "mid_trend": "unknown",
            "long_trend": "unknown",
            "signal": "unknown",
            "trend": "unknown",
            "comment": "No 'Close' column in data",
        }

    closes = data["Close"].dropna()

    if len(closes) < 20:
        last_price = _to_float(closes.iloc[-1]) if len(closes) > 0 else np.nan
        return {
            "symbol": symbol,
            "price": round(last_price, 2) if not np.isnan(last_price) else None,
            "ma20": None,
            "ma50": None,
            "ma200": None,
            "short_trend": "unknown",
            "mid_trend": "unknown",
            "long_trend": "unknown",
            "signal": "unknown",
            "trend": "unknown",
            "comment": "Not enough history to compute moving averages",
        }

    ma20_series = closes.rolling(window=20).mean()
    ma50_series = closes.rolling(window=50).mean()
    ma200_series = closes.rolling(window=200).mean()

    last_price = _to_float(closes.iloc[-1])
    ma20 = _to_float(ma20_series.iloc[-1])
    ma50 = _to_float(ma50_series.iloc[-1])
    ma200 = _to_float(ma200_series.iloc[-1])

    short_trend, _ = _classify_single_trend(last_price, ma20, "20-day MA")
    mid_trend, _ = _classify_single_trend(last_price, ma50, "50-day MA")
    long_trend, _ = _classify_single_trend(last_price, ma200, "200-day MA")

    score = 0
    for t in [short_trend, mid_trend, long_trend]:
        if t == "up":
            score += 1
        elif t == "down":
            score -= 1

    if score >= 2:
        signal = "strong uptrend"
    elif score == 1:
        signal = "mild uptrend"
    elif score == 0:
        signal = "sideways / mixed"
    elif score == -1:
        signal = "mild downtrend"
    else:
        signal = "strong downtrend"

    parts = [
        f"Short term (20d): {short_trend}",
        f"Mid term (50d): {mid_trend}",
        f"Long term (200d): {long_trend}",
    ]
    comment = "; ".join(parts)

    return {
        "symbol": symbol,
        "price": round(last_price, 2) if not np.isnan(last_price) else None,
        "ma20": round(ma20, 2) if not np.isnan(ma20) else None,
        "ma50": round(ma50, 2) if not np.isnan(ma50) else None,
        "ma200": round(ma200, 2) if not np.isnan(ma200) else None,
        "short_trend": short_trend,
        "mid_trend": mid_trend,
        "long_trend": long_trend,
        "signal": signal,
        "trend": signal,      # for backward compatibility
        "comment": comment,
    }
