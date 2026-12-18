import numpy as np
import pandas as pd


def calculate_custom_rsi_system(df: pd.DataFrame, period: int = 14) -> dict:
    """محاسبه دقیق اندیکاتور RSI All-in-One مطابق با اسکریپت Pine Script کاربر

    شامل: RSI کلاسیک، خط روند پله‌ای (0 و 100)، Stochastic RSI هموارشده و نقاط
    واگرایی Bull/Bear
    """
    close = df["Close"].copy()
    high = df["High"].copy()
    low = df["Low"].copy()

    # ۱. محاسبه Wilder RSI
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    rsi = rsi.fillna(50)

    # ۲. میانگین متحرک RSI
    rsi_sma = rsi.rolling(window=14).mean()

    # ۳. خط روند پله‌ای (trend_value: 0 یا 100 بر اساس فیلتر 40 و 60)
    trend_series = np.zeros(len(rsi))
    current_trend = 0
    for i in range(len(rsi)):
        val = rsi.iloc[i]
        if val > 60 and current_trend != 1:
            current_trend = 1
        elif val < 40 and current_trend != -1:
            current_trend = -1
        trend_series[i] = current_trend

    # 50 * trend + 50 -> اگر صعودی باشد 100، اگر نزولی باشد 0
    trend_value = pd.Series(
        np.where(
            trend_series == 1, 100.0, np.where(trend_series == -1, 0.0, 50.0)
        ),
        index=df.index,
    )

    # ۴. محاسبه Stochastic RSI و Smooth K/D
    lowest_rsi = rsi.rolling(window=14).min()
    highest_rsi = rsi.rolling(window=14).max()
    stoch_range = (highest_rsi - lowest_rsi).replace(0, np.nan)
    stoch_rsi = (100 * (rsi - lowest_rsi) / stoch_range).fillna(50)

    k = stoch_rsi.rolling(window=3).mean()
    d = k.rolling(window=3).mean()
    smooth_k = k.rolling(window=3).mean()
    smooth_d = d.rolling(window=3).mean()

    # ۵. شناسایی پیوت‌ها و واگرایی‌ها در طول سری زمانی (برای رسم برچسب Bull و Bear
        # محاسبه واگرایی‌های دقیق با منطق Pine Script
    bull_signals, bear_signals = detect_pine_divergences(
        df,
        rsi,
        pivot_left=5,
        pivot_right=5,
        range_lower=5,
        range_upper=60,
    )

    # تعیین متن برای AI Reasoner بر اساس آخرین واگرایی کشف شده
    recent_div = "ندارد"
    last_bull = bull_signals.dropna()
    last_bear = bear_signals.dropna()

    if not last_bull.empty and (len(df) - df.index.get_loc(last_bull.index[-1])) <= 15:
        recent_div = "واگرایی مثبت معمولی (سیگنال Bull تأیید شده)"
    elif (
        not last_bear.empty
        and (len(df) - df.index.get_loc(last_bear.index[-1])) <= 15
    ):
        recent_div = "واگرایی منفی معمولی (سیگنال Bear تأیید شده)"


    # بررسی پیوت‌ها در طول دیتا
    window = 5
    for i in range(20, len(df) - window):
        # بررسی پیوت کف برای Bullish
        if rsi.iloc[i] == rsi.iloc[i - window : i + window + 1].min():
            prev_window_rsi = rsi.iloc[max(0, i - 35) : i - window]
            prev_window_low = low.iloc[max(0, i - 35) : i - window]
            if len(prev_window_rsi) > 0:
                prev_min_rsi = prev_window_rsi.min()
                prev_min_low = prev_window_low.min()
                # کف جدید در قیمت، کف بالاتر در RSI
                if low.iloc[i] < prev_min_low and rsi.iloc[i] > prev_min_rsi:
                    bull_signals.iloc[i] = rsi.iloc[i]

        # بررسی پیوت سقف برای Bearish
        if rsi.iloc[i] == rsi.iloc[i - window : i + window + 1].max():
            prev_window_rsi = rsi.iloc[max(0, i - 35) : i - window]
            prev_window_high = high.iloc[max(0, i - 35) : i - window]
            if len(prev_window_rsi) > 0:
                prev_max_rsi = prev_window_rsi.max()
                prev_max_high = prev_window_high.max()
                # سقف جدید در قیمت، سقف پایین‌تر در RSI
                if high.iloc[i] > prev_max_high and rsi.iloc[i] < prev_max_rsi:
                    bear_signals.iloc[i] = rsi.iloc[i]

    last_trend_code = int(trend_series[-1])
    trend_label = (
        "مومنتوم صعودی پایدار (تثبیت بالای ۶۰)"
        if last_trend_code == 1
        else (
            "مومنتوم نزولی پایدار (شکست به زیر ۴۰)"
            if last_trend_code == -1
            else "فاز خنثی / رنج"
        )
    )

        # تعیین متن واگرایی اخیر
    recent_div = "ندارد"
    last_bull = bull_signals.dropna()
    last_bear = bear_signals.dropna()

    if not last_bull.empty and (len(df) - df.index.get_loc(last_bull.index[-1])) <= 15:
        recent_div = "واگرایی مثبت (سیگنال Bull)"
    elif not last_bear.empty and (len(df) - df.index.get_loc(last_bear.index[-1])) <= 15:
        recent_div = "واگرایی منفی (سیگنال Bear)"

    # --- این return باید کاملاً بیرون از شرط‌ها و هم‌سطح با ابتدای تابع باشد ---
    return {
        "rsi_series": rsi,
        "rsi_sma": rsi_sma,
        "trend_value": trend_value,
        "smooth_k": smooth_k,
        "smooth_d": smooth_d,
        "bull_signals": bull_signals,
        "bear_signals": bear_signals,
        "last_rsi": round(float(rsi.iloc[-1]), 2),
        "trend_label": "صعودی" if trend_value.iloc[-1] == 100 else ("نزولی" if trend_value.iloc[-1] == 0 else "خنثی"),
        "stoch_k": round(float(smooth_k.iloc[-1]), 2) if not smooth_k.empty else 50.0,
        "stoch_d": round(float(smooth_d.iloc[-1]), 2) if not smooth_d.empty else 50.0,
        "divergence": recent_div,
    }


def detect_pine_divergences(
    df: pd.DataFrame,
    rsi: pd.Series,
    pivot_left: int = 5,
    pivot_right: int = 5,
    range_lower: int = 5,
    range_upper: int = 60,
):
    """شبیه‌سازی دقیق توابع ta.pivotlow, ta.pivothigh, ta.valuewhen و _inRange

    موجود در اسکریپت Pine Script کاربر برای واگرایی‌های Regular Bull و Regular
    Bear
    """
    n = len(df)
    bull_signals = pd.Series(index=df.index, dtype=float)
    bear_signals = pd.Series(index=df.index, dtype=float)

    high = df["High"].values
    low = df["Low"].values
    rsi_vals = rsi.values

    # ۱. شناسایی دقیق نقاط پیوت سقف و کف در RSI (معادل ta.pivotlow و ta.pivothigh)
    pl_indices = []
    ph_indices = []

    for i in range(pivot_left, n - pivot_right):
        current_rsi = rsi_vals[i]

        # بررسی Pivot Low: کندل فعلی از pivot_left کندل قبل و pivot_right کندل بعد کمتر باشد
        is_pl = True
        for l in range(1, pivot_left + 1):
            if rsi_vals[i - l] <= current_rsi:
                is_pl = False
                break
        if is_pl:
            for r in range(1, pivot_right + 1):
                if rsi_vals[i + r] <= current_rsi:
                    is_pl = False
                    break
        if is_pl:
            pl_indices.append(i)

        # بررسی Pivot High: کندل فعلی از pivot_left کندل قبل و pivot_right کندل بعد بیشتر باشد
        is_ph = True
        for l in range(1, pivot_left + 1):
            if rsi_vals[i - l] >= current_rsi:
                is_ph = False
                break
        if is_ph:
            for r in range(1, pivot_right + 1):
                if rsi_vals[i + r] >= current_rsi:
                    is_ph = False
                    break
        if is_ph:
            ph_indices.append(i)

    # ۲. بررسی شرایط واگرایی معمولی صعودی (Regular Bullish: Price LL and RSI HL)
    for idx in range(1, len(pl_indices)):
        curr_p = pl_indices[idx]
        prev_p = pl_indices[idx - 1]
        bars_diff = curr_p - prev_p

        # شرط _inRange (فاصله بین 5 تا 60 کندل)
        if range_lower <= bars_diff <= range_upper:
            # قیمت: کف پایین‌تر (Price Lower Low)
            # آر‌اس‌آی: کف بالاتر (RSI Higher Low)
            if low[curr_p] < low[prev_p] and rsi_vals[curr_p] > rsi_vals[prev_p]:
                bull_signals.iloc[curr_p] = rsi_vals[curr_p]

    # ۳. بررسی شرایط واگرایی معمولی نزولی (Regular Bearish: Price HH and RSI LH)
    for idx in range(1, len(ph_indices)):
        curr_p = ph_indices[idx]
        prev_p = ph_indices[idx - 1]
        bars_diff = curr_p - prev_p

        # شرط _inRange (فاصله بین 5 تا 60 کندل)
        if range_lower <= bars_diff <= range_upper:
            # قیمت: سقف بالاتر (Price Higher High)
            # آر‌اس‌آی: سقف پایین‌تر (RSI Lower High)
            if (
                high[curr_p] > high[prev_p]
                and rsi_vals[curr_p] < rsi_vals[prev_p]
            ):
                bear_signals.iloc[curr_p] = rsi_vals[curr_p]

    return bull_signals, bear_signals

