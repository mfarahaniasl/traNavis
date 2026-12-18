"""
smart_money_analyzer.py
ماژول تحلیل ساختار و ردپای پول هوشمند (Smart Money Concepts / SMC)
پایش Swing High/Low، شکست ساختار (BOS)، تغییر جهت ساختار (CHoCH)،
هانت نقدینگی (Liquidity Sweeps) و نواحی احتمالی اردر بلاک (Order Blocks).
"""

from typing import Dict, Any, List, Optional
import numpy as np
import pandas as pd
import yfinance as yf


def find_swing_points(df: pd.DataFrame, window: int = 5) -> pd.DataFrame:
    """
    کشف سقف‌ها و کف‌های نوسانی با تأیید کندل‌های بسته شده (تعداد کندل window قبل و بعد).
    """
    df = df.copy()
    df["is_swing_high"] = False
    df["is_swing_low"] = False

    for i in range(window, len(df) - window):
        high_i = df["High"].iloc[i]
        low_i = df["Low"].iloc[i]

        is_high = True
        is_low = True

        for k in range(1, window + 1):
            if df["High"].iloc[i - k] >= high_i or df["High"].iloc[i + k] > high_i:
                is_high = False
            if df["Low"].iloc[i - k] <= low_i or df["Low"].iloc[i + k] < low_i:
                is_low = False

        if is_high:
            df.loc[df.index[i], "is_swing_high"] = True
        if is_low:
            df.loc[df.index[i], "is_swing_low"] = True

    return df


def detect_smc_structure(df: pd.DataFrame, window: int = 5) -> Dict[str, Any]:
    """
    بررسی تغییرات ساختاری بر پایه قیمت‌های بسته شده:
    - BOS (Break of Structure): ادامه ساختار روند
    - CHoCH (Change of Character): سیگنال احتمالی چرخش روند
    - Liquidity Sweeps: عبور سایه از سطح و برگشت کلوز به داخل دامنه
    - Order Blocks: آخرین کندل مخالف پیش از جهش ساختارشکن
    """
    if len(df) < (window * 2 + 10):
        return {
            "market_structure": "نامشخص (داده ناکافی)",
            "last_event": "داده کندل کافی نیست",
            "order_blocks": [],
            "sweeps": [],
            "key_levels": {"last_swing_high": None, "last_swing_low": None}
        }

    df = find_swing_points(df, window=window)

    swing_highs = df[df["is_swing_high"]]
    swing_lows = df[df["is_swing_low"]]

    last_high = swing_highs["High"].iloc[-1] if not swing_highs.empty else None
    last_low = swing_lows["Low"].iloc[-1] if not swing_lows.empty else None

    # بررسی آخرین وضعیت ساختاری در کندل‌های انتهایی
    current_trend = "خنثی / رنج"
    if len(swing_highs) >= 2 and len(swing_lows) >= 2:
        hh = swing_highs["High"].iloc[-1] > swing_highs["High"].iloc[-2]
        hl = swing_lows["Low"].iloc[-1] > swing_lows["Low"].iloc[-2]
        lh = swing_highs["High"].iloc[-1] < swing_highs["High"].iloc[-2]
        ll = swing_lows["Low"].iloc[-1] < swing_lows["Low"].iloc[-2]

        if hh and hl:
            current_trend = "صعودی ساختارمند (Bullish Structure)"
        elif lh and ll:
            current_trend = "نزولی ساختارمند (Bearish Structure)"

    recent_events = []
    sweeps = []
    order_blocks = []

    # پیمایش کندل‌های اخیر جهت کشف BOS، CHoCH و Sweep
    recent_subset = df.iloc[-(window * 4):]

    for i in range(1, len(recent_subset)):
        row = recent_subset.iloc[i]
        prev_row = recent_subset.iloc[i - 1]

        # بررسی نقدینگی و هانت (Sweep) در سقف
        if last_high and row["High"] > last_high and row["Close"] <= last_high:
            sweeps.append(f"تله نقدینگی در سقف (Bearish Sweep) حوالی {last_high:,.2f}")

        # بررسی نقدینگی و هانت (Sweep) در کف
        if last_low and row["Low"] < last_low and row["Close"] >= last_low:
            sweeps.append(f"جمع‌آوری نقدینگی در کف (Bullish Sweep) حوالی {last_low:,.2f}")

        # بررسی شکست ساختار صعودی (Bullish BOS / CHoCH)
        if last_high and row["Close"] > last_high and prev_row["Close"] <= last_high:
            event_type = "BOS صعودی" if "صعودی" in current_trend else "CHoCH صعودی (تغییر جهت)"
            recent_events.append(f"{event_type} با بسته‌شدن کندل بالای {last_high:,.2f}")
            # ثبت اردر بلاک تقاضا
            order_blocks.append({
                "type": "Demand OB",
                "price_level": float(prev_row["Low"]),
                "note": f"ناحیه تقاضای تاییدکننده حرکت بالای {last_high:,.2f}"
            })

        # بررسی شکست ساختار نزولی (Bearish BOS / CHoCH)
        if last_low and row["Close"] < last_low and prev_row["Close"] >= last_low:
            event_type = "BOS نزولی" if "نزولی" in current_trend else "CHoCH نزولی (تغییر جهت)"
            recent_events.append(f"{event_type} با بسته‌شدن کندل زیر {last_low:,.2f}")
            # ثبت اردر بلاک عرضه
            order_blocks.append({
                "type": "Supply OB",
                "price_level": float(prev_row["High"]),
                "note": f"ناحیه عرضه تاییدکننده حرکت زیر {last_low:,.2f}"
            })

    return {
        "market_structure": current_trend,
        "last_event": recent_events[-1] if recent_events else "تغییر ساختار جدید تایید نشده است",
        "recent_events": recent_events[-3:],
        "sweeps": sweeps[-2:],
        "order_blocks": order_blocks[-2:],
        "key_levels": {
            "last_swing_high": float(last_high) if last_high else None,
            "last_swing_low": float(last_low) if last_low else None
        }
    }


def analyze_smart_money(symbol: str, period: str = "6mo", interval: str = "1d") -> Dict[str, Any]:
    """
    تابع اصلی فراخوانی تحلیل پول هوشمند برای یک نماد.
    """
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period=period, interval=interval)
        if df.empty or len(df) < 25:
            return {
                "symbol": symbol,
                "status": "error",
                "message": "داده قیمت کافی از مارکت دریافت نشد."
            }

        structure = detect_smc_structure(df)
        
        # تولید متن گزارش ساختار برای الحاق به گزارش جامع
        summary_lines = [
            f"**وضعیت ساختار بازار (Market Structure):** {structure['market_structure']}",
            f"**آخرین رخداد ساختاری:** {structure['last_event']}"
        ]

        if structure["key_levels"]["last_swing_high"]:
            summary_lines.append(f"**سقف نوسانی کلیدی (Swing High):** {structure['key_levels']['last_swing_high']:,.2f}")
        if structure["key_levels"]["last_swing_low"]:
            summary_lines.append(f"**کف نوسانی کلیدی (Swing Low):** {structure['key_levels']['last_swing_low']:,.2f}")

        if structure["sweeps"]:
            summary_lines.append(f"**شواهد نقدینگی اخیر:** {', '.join(structure['sweeps'])}")

        if structure["order_blocks"]:
            ob_texts = [f"{ob['type']} در محدوده {ob['price_level']:,.2f}" for ob in structure["order_blocks"]]
            summary_lines.append(f"**نواحی سفارش مهم (Order Blocks):** {', '.join(ob_texts)}")

        return {
            "symbol": symbol,
            "status": "success",
            "structure": structure,
            "report_text": "\n".join(summary_lines)
        }

    except Exception as e:
        return {
            "symbol": symbol,
            "status": "error",
            "message": f"خطا در پردازش اسمارت‌مانی: {str(e)}"
        }
