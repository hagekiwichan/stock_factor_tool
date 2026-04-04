import pandas as pd
from pathlib import Path

INPUT_FILE = Path("data/fundamentals/fundamentals_latest.csv")
OUTPUT_FILE = Path("data/fundamentals/candidates.csv")

def main():
    if not INPUT_FILE.exists():
        raise FileNotFoundError("fundamentals_latest.csv が見つかりません。先に update_all.py を実行してください。")

    df = pd.read_csv(INPUT_FILE, encoding="utf-8-sig")

    numeric_cols = [
        "close", "trailingPE", "forwardPE", "priceToBook",
        "returnOnEquity", "dividendYield", "marketCap", "beta", "simple_score"
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    result = df.copy()

    # 必要な列があるものだけ残す
    result = result[result["trailingPE"].notna()]
    result = result[result["priceToBook"].notna()]
    result = result[result["returnOnEquity"].notna()]
    result = result[result["dividendYield"].notna()]

    # 条件
    result = result[result["trailingPE"] <= 15]
    result = result[result["priceToBook"] <= 1.5]
    result = result[result["returnOnEquity"] >= 0.10]
    result = result[result["dividendYield"] >= 0.02]

    # 小さすぎる会社を除くなら使う
    if "marketCap" in result.columns:
        result = result[(result["marketCap"].isna()) | (result["marketCap"] >= 50_000_000_000)]

    result = result.sort_values(
        by=["simple_score", "returnOnEquity", "dividendYield", "trailingPE"],
        ascending=[False, False, False, True]
    )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    display_cols = [
        "name", "ticker", "close", "trailingPE",
        "priceToBook", "returnOnEquity", "dividendYield",
        "marketCap", "simple_score"
    ]
    display_cols = [c for c in display_cols if c in result.columns]

    print("\n=== 候補銘柄 ===")
    if result.empty:
        print("条件に合う銘柄はありませんでした。")
    else:
        print(result[display_cols].to_string(index=False))

    print(f"\n保存完了: {OUTPUT_FILE}")

if __name__ == "__main__":
    main()