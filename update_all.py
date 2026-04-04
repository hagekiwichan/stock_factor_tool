import yfinance as yf
import pandas as pd
from pathlib import Path
from datetime import datetime
import traceback

DATA_DIR = Path("data")
PRICES_DIR = DATA_DIR / "prices"
FUNDAMENTALS_DIR = DATA_DIR / "fundamentals"
TICKERS_FILE = Path("tickers.csv")

PRICE_PERIOD = "6mo"
PRICE_INTERVAL = "1d"

def ensure_dirs():
    PRICES_DIR.mkdir(parents=True, exist_ok=True)
    FUNDAMENTALS_DIR.mkdir(parents=True, exist_ok=True)

def load_tickers():
    if not TICKERS_FILE.exists():
        raise FileNotFoundError("tickers.csv が見つかりません")
    df = pd.read_csv(TICKERS_FILE, encoding="utf-8-sig")
    if "name" not in df.columns or "ticker" not in df.columns:
        raise ValueError("tickers.csv には name,ticker の列が必要です")
    df = df.dropna(subset=["name", "ticker"]).copy()
    df["name"] = df["name"].astype(str).str.strip()
    df["ticker"] = df["ticker"].astype(str).str.strip()
    df = df[df["ticker"] != ""]
    return df.to_dict("records")

def safe_get(d, key, default=None):
    if isinstance(d, dict):
        return d.get(key, default)
    return default

def to_float_or_none(x):
    try:
        if pd.isna(x):
            return None
        return float(x)
    except Exception:
        return None

def latest_non_null(series):
    s = series.dropna()
    if len(s) == 0:
        return None
    return s.iloc[-1]

def fetch_price_history(ticker_code, period=PRICE_PERIOD, interval=PRICE_INTERVAL):
    ticker = yf.Ticker(ticker_code)
    hist = ticker.history(period=period, interval=interval, auto_adjust=False)

    if hist.empty:
        return pd.DataFrame()

    hist = hist.reset_index()

    date_col = None
    for c in ["Date", "Datetime"]:
        if c in hist.columns:
            date_col = c
            break

    if date_col is not None:
        hist.rename(columns={date_col: "date"}, inplace=True)
        hist["date"] = pd.to_datetime(hist["date"], errors="coerce").dt.strftime("%Y-%m-%d")

    rename_map = {
        "Open": "open",
        "High": "high",
        "Low": "low",
        "Close": "close",
        "Adj Close": "adj_close",
        "Volume": "volume",
        "Dividends": "dividends",
        "Stock Splits": "stock_splits",
    }
    hist.rename(columns=rename_map, inplace=True)

    keep_cols = [c for c in [
        "date", "open", "high", "low", "close", "adj_close",
        "volume", "dividends", "stock_splits"
    ] if c in hist.columns]

    return hist[keep_cols].copy()

def fetch_fundamentals(name, ticker_code):
    ticker = yf.Ticker(ticker_code)
    hist = ticker.history(period="5d", interval="1d", auto_adjust=False)

    latest_date = None
    latest_close = None
    if not hist.empty:
        latest_date = hist.index[-1]
        if "Close" in hist.columns:
            latest_close = to_float_or_none(latest_non_null(hist["Close"]))

    try:
        info = ticker.info
    except Exception:
        info = {}

    try:
        fast_info = dict(ticker.fast_info)
    except Exception:
        fast_info = {}

    row = {
        "name": name,
        "ticker": ticker_code,
        "date": pd.to_datetime(latest_date, errors="coerce").strftime("%Y-%m-%d") if latest_date is not None else None,
        "close": latest_close,
        "trailingPE": to_float_or_none(safe_get(info, "trailingPE")),
        "forwardPE": to_float_or_none(safe_get(info, "forwardPE")),
        "priceToBook": to_float_or_none(safe_get(info, "priceToBook")),
        "returnOnEquity": to_float_or_none(safe_get(info, "returnOnEquity")),
        "dividendYield": to_float_or_none(safe_get(info, "dividendYield")),
        "marketCap": to_float_or_none(safe_get(info, "marketCap")),
        "beta": to_float_or_none(safe_get(info, "beta")),
        "sector": safe_get(info, "sector"),
        "industry": safe_get(info, "industry"),
        "currency": safe_get(info, "currency"),
        "exchange": safe_get(info, "exchange"),
        "lastPrice_fast": to_float_or_none(safe_get(fast_info, "lastPrice")),
        "marketCap_fast": to_float_or_none(safe_get(fast_info, "marketCap")),
    }

    score = 0
    if row["trailingPE"] is not None and row["trailingPE"] <= 15:
        score += 1
    if row["priceToBook"] is not None and row["priceToBook"] <= 1.5:
        score += 1
    if row["returnOnEquity"] is not None and row["returnOnEquity"] >= 0.10:
        score += 1
    if row["dividendYield"] is not None and row["dividendYield"] >= 0.02:
        score += 1

    row["simple_score"] = score
    return row

def save_price_data(name, ticker_code, df):
    out_path = PRICES_DIR / f"{ticker_code}_prices.csv"
    df.to_csv(out_path, index=False, encoding="utf-8-sig")
    print(f"[価格保存] {name} ({ticker_code}) -> {out_path}")

def save_fundamentals(df):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    latest_path = FUNDAMENTALS_DIR / "fundamentals_latest.csv"
    archive_path = FUNDAMENTALS_DIR / f"fundamentals_{timestamp}.csv"

    df.to_csv(latest_path, index=False, encoding="utf-8-sig")
    df.to_csv(archive_path, index=False, encoding="utf-8-sig")

    print(f"[指標保存] latest -> {latest_path}")
    print(f"[指標保存] archive -> {archive_path}")

def main():
    ensure_dirs()
    ticker_list = load_tickers()
    fundamentals_rows = []

    for item in ticker_list:
        name = item["name"]
        ticker_code = item["ticker"]

        print("=" * 60)
        print(f"処理中: {name} ({ticker_code})")

        try:
            price_df = fetch_price_history(ticker_code)
            if price_df.empty:
                print(f"[警告] 株価データなし: {ticker_code}")
            else:
                save_price_data(name, ticker_code, price_df)
        except Exception as e:
            print(f"[エラー] 価格取得失敗: {ticker_code} / {e}")
            traceback.print_exc()

        try:
            row = fetch_fundamentals(name, ticker_code)
            fundamentals_rows.append(row)
            print("[指標取得]", row)
        except Exception as e:
            print(f"[エラー] 指標取得失敗: {ticker_code} / {e}")
            traceback.print_exc()
            fundamentals_rows.append({
                "name": name,
                "ticker": ticker_code,
                "date": None,
                "close": None,
                "trailingPE": None,
                "forwardPE": None,
                "priceToBook": None,
                "returnOnEquity": None,
                "dividendYield": None,
                "marketCap": None,
                "beta": None,
                "sector": None,
                "industry": None,
                "currency": None,
                "exchange": None,
                "lastPrice_fast": None,
                "marketCap_fast": None,
                "simple_score": None,
                "error": str(e),
            })

    funda_df = pd.DataFrame(fundamentals_rows)

    if not funda_df.empty:
        order_cols = [
            "name", "ticker", "date", "close",
            "trailingPE", "forwardPE", "priceToBook",
            "returnOnEquity", "dividendYield", "marketCap", "beta",
            "sector", "industry", "currency", "exchange",
            "lastPrice_fast", "marketCap_fast", "simple_score", "error"
        ]
        final_cols = [c for c in order_cols if c in funda_df.columns] + \
                     [c for c in funda_df.columns if c not in order_cols]
        funda_df = funda_df[final_cols]

        save_fundamentals(funda_df)

        print("\n=== 指標一覧 ===")
        print(funda_df)
    else:
        print("[警告] 指標データが1件も取得できませんでした。")

if __name__ == "__main__":
    main()