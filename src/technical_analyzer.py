import os
from typing import Dict, Any, List
import pandas as pd
import numpy as np
import yfinance as yf
from openai import OpenAI
from pydantic import BaseModel, Field
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from rsi_indicators import calculate_custom_rsi_system

class TechnicalAssessment(BaseModel):
    trend: str = Field(description="وضعیت روند کلی بر اساس EMAها و ابر کومو")
    ichimoku_signal: str = Field(description="وضعیت ایچیموکو: موقعیت نسبت به ابر، کراس تنکان/کیجون")
    ema_structure: str = Field(description="آرایش میانگین‌های متحرک 20، 50 و 200 روزه")
    rsi_status: str = Field(description="تحلیل مومنتوم RSI و اشباع خرید/فروش")
    trade_bias: str = Field(description="جهت‌گیری راهبردی و اجرایی معامله")
    key_supports: List[float] = Field(description="سطوح کلیدی حمایت")
    key_resistances: List[float] = Field(description="سطوح کلیدی مقاومت")
    risk_assessment: str = Field(default="", description="ارزیابی ریسک و هشدارها")
    summary: str = Field(default="", description="جمع‌بندی تحلیلی برای پایش هفتگی")
    one_paragraph_summary: str = Field(default="", description="جمع‌بندی مدیریتی در یک بند")



def calculate_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def calculate_ichimoku(df: pd.DataFrame) -> pd.DataFrame:
    high_9 = df["High"].rolling(window=9).max()
    low_9 = df["Low"].rolling(window=9).min()
    df["Tenkan"] = (high_9 + low_9) / 2

    high_26 = df["High"].rolling(window=26).max()
    low_26 = df["Low"].rolling(window=26).min()
    df["Kijun"] = (high_26 + low_26) / 2

    df["Senkou_A"] = ((df["Tenkan"] + df["Kijun"]) / 2).shift(26)

    high_52 = df["High"].rolling(window=52).max()
    low_52 = df["Low"].rolling(window=52).min()
    df["Senkou_B"] = ((high_52 + low_52) / 2).shift(26)

    df["Chikou"] = df["Close"].shift(-26)
    
# فراخوانی سیستم RSI سفارشی شما
    rsi_data = calculate_custom_rsi_system(df, period=14)
    # حالا متغیر rsi_data کاملاً تعریف‌شده است و می‌توانید مقادیر آن را استخراج کنید:
    current_rsi = rsi_data["last_rsi"]
    rsi_trend = rsi_data["trend_label"]
    stoch_values = f"K:{rsi_data['stoch_k']} | D:{rsi_data['stoch_d']}"
    divergence_status = rsi_data["divergence"]
    df["RSI"] = rsi_data["rsi_series"]
    
    return df

def find_support_resistance(df: pd.DataFrame, window: int = 5):
    highs = df['High'].values
    lows = df['Low'].values
    supports, resistances = [], []
    
    for i in range(window, len(df) - window):
        if lows[i] == min(lows[i-window:i+window+1]):
            supports.append(round(float(lows[i]), 2))
        if highs[i] == max(highs[i-window:i+window+1]):
            resistances.append(round(float(highs[i]), 2))
            
    current_price = float(df['Close'].iloc[-1])
    valid_supports = sorted([s for s in supports if s < current_price], reverse=True)[:3]
    valid_resistances = sorted([r for r in resistances if r > current_price])[:3]
    
    if not valid_supports:
        valid_supports = [round(current_price * 0.95, 2)]
    if not valid_resistances:
        valid_resistances = [round(current_price * 1.05, 2)]
        
    return valid_supports, valid_resistances

def generate_technical_chart(
    symbol: str, df: pd.DataFrame, supports: list, resistances: list
) -> str:
  os.makedirs("../static/charts", exist_ok=True)
  chart_path = f"../static/charts/tech_{symbol.replace('-', '_')}.png"

  plt.style.use("dark_background")
  fig, (ax1, ax2) = plt.subplots(
      2, 1, figsize=(11, 7), gridspec_kw={"height_ratios": [3, 1]}, sharex=True
  )
  sub_df = df.tail(90).copy()

  # ------------------ پنل قیمت و ایچیموکو (ax1) ------------------
  ax1.plot(
      sub_df.index,
      sub_df["Close"],
      label="Close",
      color="#FFFFFF",
      linewidth=1.5,
  )
  ax1.plot(
      sub_df.index,
      sub_df["EMA20"],
      label="EMA 20",
      color="#00E5FF",
      linewidth=1.1,
      alpha=0.9,
  )
  ax1.plot(
      sub_df.index,
      sub_df["EMA50"],
      label="EMA 50",
      color="#FFD600",
      linewidth=1.1,
      alpha=0.9,
  )
  ax1.plot(
      sub_df.index,
      sub_df["EMA200"],
      label="EMA 200",
      color="#FF1744",
      linewidth=1.3,
      alpha=0.9,
  )

  if "Senkou_A" in sub_df.columns and "Senkou_B" in sub_df.columns:
    ax1.plot(
        sub_df.index,
        sub_df["Tenkan"],
        label="Tenkan",
        color="#29B6F6",
        linestyle="--",
        linewidth=0.9,
        alpha=0.7,
    )
    ax1.plot(
        sub_df.index,
        sub_df["Kijun"],
        label="Kijun",
        color="#AB47BC",
        linestyle="--",
        linewidth=0.9,
        alpha=0.7,
    )
    ax1.fill_between(
        sub_df.index,
        sub_df["Senkou_A"],
        sub_df["Senkou_B"],
        where=(sub_df["Senkou_A"] >= sub_df["Senkou_B"]),
        color="green",
        alpha=0.18,
        label="Bullish Cloud",
    )
    ax1.fill_between(
        sub_df.index,
        sub_df["Senkou_A"],
        sub_df["Senkou_B"],
        where=(sub_df["Senkou_A"] < sub_df["Senkou_B"]),
        color="red",
        alpha=0.18,
        label="Bearish Cloud",
    )

  for sup in supports:
    ax1.axhline(y=sup, color="#00E676", linestyle=":", alpha=0.6, linewidth=1.2)
  for res in resistances:
    ax1.axhline(y=res, color="#FF5252", linestyle=":", alpha=0.6, linewidth=1.2)

  ax1.set_title(
      f"Technical Analysis: {symbol}", color="#E0E0E0", fontsize=12, pad=10
  )
  ax1.grid(True, linestyle="--", alpha=0.25)
  ax1.legend(loc="upper left", fontsize=8, facecolor="#1E1E1E", edgecolor="none")
  ax1.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))

  # ------------------ پنل اختصاصی RSI All-in-One (ax2) ------------------
  # ۱. رژیم روند مومنتومی (خط پله‌ای آبی)
  if "RSI_Trend_Value" in sub_df.columns:
    ax2.step(
        sub_df.index,
        sub_df["RSI_Trend_Value"],
        where="post",
        color="#2979FF",
        linewidth=2.2,
        label="Trend Regime",
    )

  # ۲. سطوح مرجع افقی استاندارد
  ax2.axhline(
      70, color="#FF5252", linestyle="--", alpha=0.35, linewidth=0.8
  )  # اشباع خرید
  ax2.axhline(
      30, color="#00E676", linestyle="--", alpha=0.35, linewidth=0.8
  )  # اشباع فروش
  ax2.axhline(
      60, color="#2979FF", linestyle=":", alpha=0.35, linewidth=0.8
  )  # مرز رژیم صعودی
  ax2.axhline(
      40, color="#2979FF", linestyle=":", alpha=0.35, linewidth=0.8
  )  # مرز رژیم نزولی

  # ۳. استوکستیک RSI هموار شده (%K و %D)
  if "Stoch_K" in sub_df.columns and "Stoch_D" in sub_df.columns:
    ax2.plot(
        sub_df.index,
        sub_df["Stoch_K"],
        color="#448AFF",
        linewidth=0.9,
        alpha=0.75,
        label="Stoch K",
    )
    ax2.plot(
        sub_df.index,
        sub_df["Stoch_D"],
        color="#FF9100",
        linewidth=0.9,
        alpha=0.75,
        label="Stoch D",
    )

  # ۴. میانگین متحرک RSI (زرد رنگ)
  if "RSI_SMA" in sub_df.columns:
    ax2.plot(
        sub_df.index,
        sub_df["RSI_SMA"],
        color="#FFD600",
        linewidth=1.4,
        label="RSI SMA",
    )

  # ۵. خط اصلی RSI (سفید شفاف)
  ax2.plot(
      sub_df.index,
      sub_df["RSI"],
      color="#FFFFFF",
      linewidth=1.4,
      label="RSI (14)",
  )

  # ۶. برچسب‌ها و نقاط واگرایی (Bull / Bear)
  if "Bull_Div" in sub_df.columns:
    bull_pts = sub_df["Bull_Div"].dropna()
    for date_idx, val in bull_pts.items():
      ax2.scatter(
          date_idx,
          val,
          color="#00E676",
          s=35,
          zorder=6,
          edgecolors="#000000",
          linewidth=0.6,
      )
      ax2.annotate(
          "Bull",
          xy=(date_idx, val),
          xytext=(0, -16),
          textcoords="offset points",
          bbox=dict(
              boxstyle="round,pad=0.25",
              fc="#00C853",
              ec="none",
              alpha=0.9,
          ),
          color="white",
          fontsize=7.5,
          fontweight="bold",
          ha="center",
          va="top",
          zorder=7,
      )

  if "Bear_Div" in sub_df.columns:
    bear_pts = sub_df["Bear_Div"].dropna()
    for date_idx, val in bear_pts.items():
      ax2.scatter(
          date_idx,
          val,
          color="#FF1744",
          s=35,
          zorder=6,
          edgecolors="#000000",
          linewidth=0.6,
      )
      ax2.annotate(
          "Bear",
          xy=(date_idx, val),
          xytext=(0, 14),
          textcoords="offset points",
          bbox=dict(
              boxstyle="round,pad=0.25",
              fc="#D50000",
              ec="none",
              alpha=0.9,
          ),
          color="white",
          fontsize=7.5,
          fontweight="bold",
          ha="center",
          va="bottom",
          zorder=7,
      )

  ax2.set_ylim(-5, 105)
  ax2.grid(True, linestyle="--", alpha=0.2)
  ax2.legend(
      loc="upper left",
      fontsize=7,
      facecolor="#181A20",
      edgecolor="none",
      ncol=6,
  )

  plt.tight_layout()
  plt.savefig(chart_path, dpi=120)
  plt.close()

  return chart_path


def run_technical_analysis(symbol: str) -> Dict[str, Any]:
    yf_symbol = "GC=F" if symbol in ["XAU", "XAUUSD"] else symbol

    ticker = yf.Ticker(yf_symbol)
    df = ticker.history(period="1y", interval="1d")

    if df.empty or len(df) < 55:
        raise ValueError(f"داده‌های کافی برای تحلیل تکنیکال نماد {symbol} موجود نیست.")

    df["EMA20"] = df["Close"].ewm(span=20, adjust=False).mean()
    df["EMA50"] = df["Close"].ewm(span=50, adjust=False).mean()
    df["EMA200"] = df["Close"].ewm(span=200, adjust=False).mean()
    df["RSI"] = calculate_rsi(df["Close"], period=14)
    # فراخوانی سیستم سفارشی RSI شما
    # اجرای سیستم سفارشی شما
    rsi_data = calculate_custom_rsi_system(df, period=14)

# افزودن سری‌ها به دیتابیس برای رسم چارت
    df["RSI"] = rsi_data["rsi_series"]
    df["RSI_SMA"] = rsi_data["rsi_sma"]
    df["RSI_Trend_Value"] = rsi_data["trend_value"]
    df["Stoch_K"] = rsi_data["smooth_k"]
    df["Stoch_D"] = rsi_data["smooth_d"]
    df["Bull_Div"] = rsi_data["bull_signals"]
    df["Bear_Div"] = rsi_data["bear_signals"]
 
    df = calculate_ichimoku(df)

    supports, resistances = find_support_resistance(df)
    chart_image_path = generate_technical_chart(symbol, df, supports, resistances)

    last_close = round(float(df["Close"].iloc[-1]), 2)
    last_rsi = round(float(df["RSI"].iloc[-1]), 1)
    ema20 = round(float(df["EMA20"].iloc[-1]), 2)
    ema50 = round(float(df["EMA50"].iloc[-1]), 2)
    ema200 = round(float(df["EMA200"].iloc[-1]), 2) if not np.isnan(df["EMA200"].iloc[-1]) else "نامشخص"

    tenkan = round(float(df["Tenkan"].iloc[-1]), 2)
    kijun = round(float(df["Kijun"].iloc[-1]), 2)
    senkou_a = round(float(df["Senkou_A"].iloc[-1]), 2) if not np.isnan(df["Senkou_A"].iloc[-1]) else None
    senkou_b = round(float(df["Senkou_B"].iloc[-1]), 2) if not np.isnan(df["Senkou_B"].iloc[-1]) else None

    if senkou_a and senkou_b:
        top_cloud = max(senkou_a, senkou_b)
        bottom_cloud = min(senkou_a, senkou_b)
        if last_close > top_cloud:
            ichimoku_pos = "بالای ابر کومو (روند صعودی)"
        elif last_close < bottom_cloud:
            ichimoku_pos = "زیر ابر کومو (روند نزولی)"
        else:
            ichimoku_pos = "داخل ابر کومو (نوسانی)"
    else:
        ichimoku_pos = "در حال تشکیل"

    prompt = f"""
تحلیل تکنیکال نماد {symbol}:
- قیمت: {last_close}
- RSI: {last_rsi}
- EMA 20/50/200: {ema20}, {ema50}, {ema200}
- ایچیموکو: Tenkan={tenkan}, Kijun={kijun}, موقعیت={ichimoku_pos}
- حمایت‌ها: {supports}
- مقاومت‌ها: {resistances}
"""

    client = OpenAI(
        api_key=os.getenv("GAPGPT_API_KEY"),
        base_url="https://api.gapgpt.ir/v1"
    )

    completion = client.beta.chat.completions.parse(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": "تحلیل‌گر ارشد بازارهای مالی."},
            {"role": "user", "content": prompt}
        ],
        response_format=TechnicalAssessment,
        temperature=0.2
    )

    assessment_obj = completion.choices[0].message.parsed
    metrics_data = {
        "close": last_close,
        "rsi": last_rsi,
        "rsi_trend": rsi_data["trend_label"],
        "ema20": ema20,
        "ema50": ema50,
        "ema200": ema200,
        "tenkan": tenkan,
        "kijun": kijun,
        "ichimoku_pos": ichimoku_pos,
        "kumo_status": ichimoku_pos  # اضافه شد برای تطابق با app.py
    }


    return {
        "symbol": symbol,
        "image_path": chart_image_path,
        "chart_path": chart_image_path,
        "assessment": assessment_obj,
        "analysis": assessment_obj.summary,
        "metrics": metrics_data,
        "indicators": metrics_data,
        "supports": supports,
        "resistances": resistances
    }

