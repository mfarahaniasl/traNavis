"""
traNavis - Market Data Ingestion
دریافت داده‌های زنده دارایی‌های منتخب: کریپتو، طلا، نفت، شاخص‌های آمریکا و نوسان‌نماهای کلان
"""

from datetime import datetime
from typing import Dict, Any
import yfinance as yf

# سبد استاندارد و جامع: ۵ رمز ارز برتر + طلا و نفت + نوسان‌نماها و بازار آمریکا
DEFAULT_TICKERS: Dict[str, str] = {
    # ۵ رمزارز برتر بازار
    "BTC-USD": "Bitcoin (BTC)",
    "ETH-USD": "Ethereum (ETH)",
    "SOL-USD": "Solana (SOL)",
    "BNB-USD": "BNB Chain (BNB)",
    "XRP-USD": "Ripple (XRP)",
    
    # طلا و انرژی
    "GC=F": "Gold (XAU/USD)",
    "CL=F": "Crude Oil (WTI)",
    
    # بازار سهام آمریکا
    "SPY": "S&P 500 Index ETF",
    "QQQ": "Nasdaq 100 ETF",
    
    # نوسان‌نماها و رژیم نقدینگی کلان
    "^VIX": "CBOE Volatility Index (VIX)",
    "DX-Y.NYB": "US Dollar Index (DXY)",
    "^TNX": "US 10-Year Treasury Yield",
    "^TYX": "US 30-Year Treasury Yield",
    "HYG": "High Yield Corporate Bond (Credit Risk)",
    "TIP": "TIPS Bond ETF (Real Yield Proxy)",
}

TICKERS = DEFAULT_TICKERS.copy()


def fetch_market_snapshot(tickers_dict: Dict[str, str] = None) -> Dict[str, Dict[str, Any]]:
    """دریافت آخرین قیمت و نوسانات دارایی‌ها از طریق yfinance"""
    target_tickers = tickers_dict if tickers_dict else TICKERS
    snapshot: Dict[str, Dict[str, Any]] = {}

    for symbol, label in target_tickers.items():
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period="1mo")

            if hist.empty or len(hist) < 2:
                snapshot[symbol] = {
                    "label": label,
                    "error": "داده‌ای یافت نشد",
                }
                continue

            current_price = hist["Close"].iloc[-1]
            prev_close = hist["Close"].iloc[-2]
            daily_change_pct = ((current_price - prev_close) / prev_close) * 100

            if len(hist) >= 5:
                week_ago_close = hist["Close"].iloc[-5]
                weekly_change_pct = ((current_price - week_ago_close) / week_ago_close) * 100
            else:
                weekly_change_pct = daily_change_pct

            snapshot[symbol] = {
                "label": label,
                "current_price": round(float(current_price), 2),
                "daily_change_pct": round(float(daily_change_pct), 2),
                "weekly_change_pct": round(float(weekly_change_pct), 2),
            }

        except Exception as e:
            snapshot[symbol] = {
                "label": label,
                "error": str(e),
            }

    return snapshot


def format_snapshot_for_ai(snapshot: Dict[str, Dict[str, Any]]) -> str:
    """آماده‌سازی ماتریس فشرده کمّی جهت ارسال به موتور استنتاج"""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [f"=== داده‌های کمّی بازار در تاریخ {now_str} ==="]

    for sym, data in snapshot.items():
        label = data.get("label", sym)
        if "error" in data:
            lines.append(f"- {sym} ({label}): خطا در دریافت داده")
        else:
            p = data['current_price']
            d = data['daily_change_pct']
            w = data['weekly_change_pct']
            lines.append(
                f"- {sym} ({label}): قیمت {p} | روزانه {d:+0.2f}% | هفتگی {w:+0.2f}%"
            )

    return "\n".join(lines)


if __name__ == "__main__":
    print("در حال دریافت داده‌های زنده از بازار...")
    snap = fetch_market_snapshot()
    print(format_snapshot_for_ai(snap))

