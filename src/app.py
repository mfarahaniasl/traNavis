from pathlib import Path
from datetime import datetime
import json
import html

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from market_data import DEFAULT_TICKERS, fetch_market_snapshot, format_snapshot_for_ai
from news_fetcher import fetch_recent_headlines, format_news_for_ai, analyze_headlines_fast
from ai_reasoner import generate_macro_assessment
from history_manager import save_report, get_recent_reports_context
from technical_analyzer import run_technical_analysis
from smart_money_analyzer import analyze_smart_money

# -------------------- تنظیمات و فایل‌های محلی --------------------
BASE_DIR = Path(__file__).resolve().parent
SETTINGS_FILE = BASE_DIR / "chart_settings.json"
WATCHLIST_FILE = BASE_DIR / "user_watchlist.json"
REPORTS_DIR = BASE_DIR / "../reports"
REPORTS_DIR.mkdir(exist_ok=True)

# نگاشت استاندارد نمادها به TradingView
TV_SYMBOLS = {
    "BTC-USD": "BINANCE:BTCUSDT",
    "ETH-USD": "BINANCE:ETHUSDT",
    "SOL-USD": "BINANCE:SOLUSDT",
    "BNB-USD": "BINANCE:BNBUSDT",
    "XRP-USD": "BINANCE:XRPUSDT",
    "GC=F": "OANDA:XAUUSD",
    "XAU": "OANDA:XAUUSD",
    "CL=F": "NYMEX:CL1!",
    "SPY": "AMEX:SPY",
    "QQQ": "NASDAQ:QQQ",
    "^VIX": "CBOE:VIX",
    "DX-Y.NYB": "CAPITALCOM:DXY",
    "^TNX": "TVC:US10Y",
    "^TYX": "TVC:US30Y",
    "HYG": "AMEX:HYG",
    "TIP": "AMEX:TIP",
}

def load_user_tickers():
    if WATCHLIST_FILE.exists():
        try:
            return json.loads(WATCHLIST_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return DEFAULT_TICKERS.copy()

def save_user_tickers(tickers_dict):
    WATCHLIST_FILE.write_text(json.dumps(tickers_dict, ensure_ascii=False, indent=2), encoding="utf-8")

def load_chart_settings(default_sym):
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        return data
    except Exception:
        return {"symbol": default_sym, "interval": "D"}

def save_chart_settings(symbol, interval):
    SETTINGS_FILE.write_text(
        json.dumps({"symbol": symbol, "interval": interval}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

def get_attr(obj, name, default="—"):
    return getattr(obj, name, default)

def build_report_markdown(assessment, news, smart_money=None):
    points = getattr(assessment, "key_takeaways", getattr(assessment, "key_points", []))
    lines = [
        "# گزارش راهبردی traNavis",
        f"**زمان تهیه:** {datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')}",
        "",
        f"- **رژیم کلان:** {get_attr(assessment, 'macro_regime')}",
        f"- **سطح ریسک:** {get_attr(assessment, 'risk_level')}",
        f"- **واگرایی نقدینگی:** {'بله' if get_attr(assessment, 'liquidity_divergence', False) else 'خیر'}",
        f"- **نیاز به اقدام:** {'بله' if get_attr(assessment, 'action_required', False) else 'خیر'}",
        "",
        "## خلاصه اجرایی",
        str(get_attr(assessment, "one_minute_summary", "")),
        "",
        "## نکات کلیدی",
    ]
    for point in points or []:
        lines.append(f"- {point}")

    # بخش اخبار مرتبط
    lines.extend(["", "## اخبار استفاده‌شده"])
    for item in news or []:
        lines.append(f"- [{item.get('category', 'خبر')}] [{item.get('title', '')}]({item.get('link', '')})")

    # الحاق بخش تحلیل ساختار و ردپای پول هوشمند (SMC)
    lines.extend(["", "## 🏦 تحلیل ساختار و ردپای نقدینگی (Smart Money)"])
    if smart_money:
        if isinstance(smart_money, str):
            lines.append(smart_money)
        elif isinstance(smart_money, dict):
            # اگر دیکشنری حاصل از analyze_smart_money ارسال شده باشد
            if "report_text" in smart_money:
                lines.append(smart_money["report_text"])
            elif "summary" in smart_money:
                lines.append(smart_money["summary"])
            else:
                lines.append(str(smart_money))
    else:
        lines.append("- داده یا تحلیل پول هوشمند برای این دوره الصاق نشده است.")

    return "\n".join(lines)



# -------------------- تنظیمات صفحه Streamlit --------------------
st.set_page_config(
    page_title="traNavis | Market Cockpit",
    page_icon="🧭",
    layout="wide",
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 0.8rem; padding-bottom: 2rem;}
    .news-card {
        background: #141720;
        border-radius: 8px;
        padding: 12px 14px;
        margin-bottom: 12px;
        border: 1px solid #232838;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown("<h4 style='margin-bottom: 8px;'>🧭 traNavis | کاک‌پیت پایش نوسان‌نماها و تحلیل رژیم بازار</h4>", unsafe_allow_html=True)

current_tickers = load_user_tickers()

@st.cache_data(ttl=300)
def load_watchlist(tickers_to_fetch):
    snapshot = fetch_market_snapshot(tickers_to_fetch)
    rows = []
    for symbol, info in snapshot.items():
        if "error" not in info:
            rows.append({
                "نماد": symbol,
                "آخرین قیمت": info.get("current_price"),
                "روزانه٪": info.get("daily_change_pct"),
                "هفتگی٪": info.get("weekly_change_pct"),
                "_label": info.get("label", symbol),
            })
    return pd.DataFrame(rows)

df_watch = load_watchlist(current_tickers)
first_sym = next(iter(current_tickers.keys())) if current_tickers else "BTC-USD"
saved_settings = load_chart_settings(first_sym)

if "active_symbol" not in st.session_state:
    st.session_state.active_symbol = saved_settings.get("symbol", first_sym)

if "chart_interval" not in st.session_state:
    st.session_state.chart_interval = saved_settings.get("interval", "D")

# -------------------- بخش بالا: دیده‌بان و چارت --------------------
watch_col, chart_col = st.columns([1.1, 2.9], gap="small")

with watch_col:
    st.markdown("##### 📊 دیده‌بان فشرده")
    
    if not df_watch.empty:
        display_df = df_watch[["نماد", "آخرین قیمت", "روزانه٪", "هفتگی٪"]]
        
        event = st.dataframe(
            display_df,
            hide_index=True,
            use_container_width=True,
            height=430,
            column_config={
                "آخرین قیمت": st.column_config.NumberColumn(format="%,.2f"),
                "روزانه٪": st.column_config.NumberColumn(format="%+.2f%%"),
                "هفتگی٪": st.column_config.NumberColumn(format="%+.2f%%"),
            },
            on_select="rerun",
            selection_mode="single-row",
            key="watchlist_table",
        )
        
        selected_rows = event.selection.rows
        if selected_rows:
            clicked_symbol = display_df.iloc[selected_rows[0]]["نماد"]
            if clicked_symbol != st.session_state.active_symbol:
                st.session_state.active_symbol = clicked_symbol
                save_chart_settings(clicked_symbol, st.session_state.chart_interval)
                st.rerun()

    with st.expander("⚙️ مدیریت و ویرایش دیده‌بان"):
        c_add1, c_add2 = st.columns([1.5, 1])
        new_sym = c_add1.text_input("نماد جدید (مثلاً SOL-USD یا XAU)", key="new_sym_input")
        if c_add2.button("➕ افزودن", use_container_width=True):
            if new_sym and new_sym not in current_tickers:
                current_tickers[new_sym] = new_sym
                save_user_tickers(current_tickers)
                st.cache_data.clear()
                st.success(f"{new_sym} اضافه شد.")
                st.rerun()

        c_del1, c_del2 = st.columns([1.5, 1])
        sym_to_del = c_del1.selectbox("انتخاب نماد برای حذف", list(current_tickers.keys()), key="del_sym_select")
        if c_del2.button("🗑️ حذف", use_container_width=True):
            if sym_to_del in current_tickers and len(current_tickers) > 1:
                del current_tickers[sym_to_del]
                save_user_tickers(current_tickers)
                if st.session_state.active_symbol == sym_to_del:
                    st.session_state.active_symbol = next(iter(current_tickers.keys()))
                st.cache_data.clear()
                st.rerun()

with chart_col:
    active_symbol = st.session_state.active_symbol
    active_label = current_tickers.get(active_symbol, active_symbol)

    c_head, c_select = st.columns([2.5, 1])
    with c_head:
        st.markdown(f"##### 📈 چارت فعال: `{active_symbol}` — <small>{active_label}</small>", unsafe_allow_html=True)
    with c_select:
        intervals = {
            "۱ دقیقه": "1", "۵ دقیقه": "5", "۱۵ دقیقه": "15",
            "۱ ساعت": "60", "۴ ساعت": "240", "روزانه": "D", "هفتگی": "W"
        }
        curr_int = st.session_state.chart_interval
        selected_label = next((k for k, v in intervals.items() if v == curr_int), "روزانه")
        chosen_label = st.selectbox(
            "تایم‌فریم", list(intervals.keys()),
            index=list(intervals.keys()).index(selected_label),
            label_visibility="collapsed",
            key="interval_picker"
        )
        if intervals[chosen_label] != curr_int:
            st.session_state.chart_interval = intervals[chosen_label]
            save_chart_settings(active_symbol, st.session_state.chart_interval)
            st.rerun()

    # نگاشت TradingView بدون استفاده از f-string آسیب‌پذیر
    tv_symbol = TV_SYMBOLS.get(active_symbol, active_symbol)
    if active_symbol in ["XAU", "GC=F"]:
        tv_symbol = "OANDA:XAUUSD"

    html_template = """
    <div id="tv-chart-container" style="height:530px;width:100%;"></div>
    <script src="https://s3.tradingview.com/tv.js"></script>
    <script>
      new TradingView.widget({
        "autosize": true,
        "symbol": __TV_SYMBOL__,
        "interval": __INTERVAL__,
        "timezone": "Etc/UTC",
        "theme": "dark",
        "style": "1",
        "locale": "en",
        "enable_publishing": false,
        "hide_top_toolbar": false,
        "hide_side_toolbar": false,
        "allow_symbol_change": true,
        "save_image": true,
        "withdateranges": true,
        "details": true,
        "container_id": "tv-chart-container"
      });
    </script>
    """
    tv_html = html_template.replace("__TV_SYMBOL__", json.dumps(tv_symbol)).replace(
        "__INTERVAL__", json.dumps(st.session_state.chart_interval)
    )
    components.html(tv_html, height=540, scrolling=False)


# -------------------- بخش پایین: پنل‌ها (تب‌ها) --------------------
st.markdown("---")
tab_news, tab_report, tab_tech = st.tabs([
    "📰 پنل پایش اخبار و تحلیل پیامد (AI TipBox)",
    "📑 پنل گزارش جامع بازار (Macro Assessment)",
    "🎯 تحلیل تکنیکال هوشمند (RSI, EMA, Ichimoku)"
])

with tab_news:
    st.markdown("##### رویدادها و تیترهای مهم ۲۴ ساعت اخیر به همراه پیامد بازار")
    
    @st.cache_data(ttl=600)
    def get_cached_news_data():
        news_items = fetch_recent_headlines(max_items=12)
        insights = analyze_headlines_fast(news_items)
        return news_items, insights

    with st.spinner("واکشی و پردازش چندوجهی اخبار و تیترها..."):
        news_items, news_insights = get_cached_news_data()

    if news_items:
        insights_map = {item.get("id", idx+1): item for idx, item in enumerate(news_insights)}
        col_left, col_right = st.columns(2, gap="medium")
        
        for idx, item in enumerate(news_items):
            target_col = col_left if idx % 2 == 0 else col_right
            title = html.escape(item.get("title", "بدون عنوان"))
            link = item.get("link", "#")
            category = html.escape(item.get("category", "خبر"))
            published = html.escape(item.get("published", ""))

            insight = insights_map.get(idx + 1, {})
            takeaway = insight.get("takeaway", "تحلیلی ثبت نشده است.")
            impact = insight.get("impact", "خنثی")

            tag_color = "#3b82f6"
            if "مثبت" in impact:
                tag_color = "#10b981"
            elif "منفی" in impact:
                tag_color = "#ef4444"
            elif "ریسک" in impact or "هشدار" in impact:
                tag_color = "#f59e0b"

            with target_col:
                st.markdown(
                    f"""
                    <div class="news-card">
                        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
                            <span style="font-size: 11px; color: #94a3b8;">{category} &bull; <small>{published[:22]}</small></span>
                            <span style="font-size: 11px; font-weight: bold; background-color: {tag_color}22; color: {tag_color}; border: 1px solid {tag_color}; border-radius: 4px; padding: 2px 8px;">{impact}</span>
                        </div>
                        <div style="font-size: 13.5px; line-height: 1.45; margin-bottom: 8px;">
                            <a href="{link}" target="_blank" style="color: #60a5fa; text-decoration: none;">{title}</a>
                        </div>
                        <div style="direction: rtl; text-align: right; background-color: #1e2430; padding: 8px 12px; border-radius: 6px; font-size: 12.5px; color: #f1f5f9; border-right: 3px solid {tag_color}; line-height: 1.5;">
                            💡 <b>پیامد:</b> {takeaway}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
    else:
        st.info("در حال حاضر ارتباط با منابع فید برقرار نشد.")

with tab_report:
    st.markdown("##### استنتاج جامع هوش مصنوعی بر اساس رژیم نقدینگی، نوسان‌نماها و سوابق پیوسته")
    
    if st.button("🚀 تهیه و ذخیرهٔ گزارش راهبردی جدید", type="primary"):
        with st.spinner("تحلیل داده‌های کلان، پردازش احساس بازار و همگام‌سازی با سوابق تاریخی..."):
            try:
                # اصلاح نام متغیر به active_symbol برای جلوگیری از NameError
                current_symbol = st.session_state.get("active_symbol", "BTC-USD")
                
                snapshot = fetch_market_snapshot(current_tickers)
                quant_summary = format_snapshot_for_ai(snapshot)
                recent_news = fetch_recent_headlines(max_items=10)
                news_summary = format_news_for_ai(recent_news)
                history_summary = get_recent_reports_context(limit=5)
                
                # فراخوانی امن تحلیلگر اسمارت مانی
                smc_res = analyze_smart_money(current_symbol)
                st.session_state["smc_res"] = smc_res

                context = f"{history_summary}\n\n{quant_summary}\n\n{news_summary}"
                assessment = generate_macro_assessment(context)

                save_report(assessment, recent_news)
                report_text = build_report_markdown(
                    assessment, 
                    recent_news,
                    smart_money=smc_res.get("report_text") if smc_res.get("status") == "success" else None
                )
                
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                report_path = REPORTS_DIR / f"report_{timestamp}.md"
                report_path.write_text(report_text, encoding="utf-8")

                st.session_state["assessment"] = assessment
                st.session_state["report_text"] = report_text
                st.session_state["report_path"] = str(report_path)
                st.session_state["report_news"] = recent_news
                st.success(f"گزارش در پایگاه‌داده و مسیر زیر ذخیره گردید: {report_path.name}")

            except Exception as exc:
                st.error(f"خطا در تولید گزارش: {exc}")

    if "assessment" in st.session_state:
        report = st.session_state["assessment"]
        
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("رژیم کلان", get_attr(report, "macro_regime"))
        k2.metric("سطح ریسک", get_attr(report, "risk_level"))
        k3.metric("واگرایی نقدینگی", "بله" if get_attr(report, "liquidity_divergence", False) else "خیر")
        k4.metric("نیاز به اقدام", "بله" if get_attr(report, "action_required", False) else "خیر — صبر")

        st.markdown("###### 📝 خلاصه یک‌دقیقه‌ای اجرایی")
        st.info(get_attr(report, "one_minute_summary", ""))

        points = getattr(report, "key_takeaways", getattr(report, "key_points", []))
        if points:
            st.markdown("###### 🔍 نکات راهبردی")
            for pt in points:
                st.markdown(f"- {pt}")

        # نمایش نتایج اسمارت‌مانی روی داشبورد (اگر موجود باشد)
        if "smc_res" in st.session_state:
            smc = st.session_state["smc_res"]
            st.markdown("---")
            st.markdown("###### 🏦 تحلیل ساختار بازار و ردپای پول هوشمند (Smart Money)")
            if smc.get("status") == "success":
                st.info(smc["report_text"])
            else:
                st.warning(smc.get("message", "داده‌های اسمارت‌مانی در دسترس نیست."))

        report_text = st.session_state.get("report_text", "")
        if report_text:
            st.download_button(
                "⬇️ دانلود فایل گزارش Markdown",
                data=report_text,
                file_name=Path(st.session_state["report_path"]).name,
                mime="text/markdown",
            )

with tab_tech:
    st.markdown(f"##### 🎯 تحلیل تکنیکال و رفتار قیمتی برای نماد انتخابی: `{active_symbol}`")
    
    col_t1, _ = st.columns([1, 3])
    with col_t1:
        run_tech = st.button("⚡ تحلیل تکنیکال این دارایی", type="primary", use_container_width=True)

    if run_tech or f"tech_res_{active_symbol}" in st.session_state:
        if run_tech:
            with st.spinner(f"در حال استخراج داده‌ها، محاسبه RSI، ابر کومو و EMA(20,50,200) برای {active_symbol}..."):
                try:
                    res = run_technical_analysis(active_symbol)
                    st.session_state[f"tech_res_{active_symbol}"] = res
                except Exception as ex:
                    st.error(f"خطا در تحلیل تکنیکال: {ex}")

        cached_res = st.session_state.get(f"tech_res_{active_symbol}")
        if cached_res:
            tech_ai = cached_res["assessment"]
            img_path = cached_res["image_path"]
            m = cached_res["metrics"]

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("روند کلی", tech_ai.trend)
            m2.metric("ایچیموکو", m["kumo_status"])
            m3.metric("مومنتوم (RSI)", f"{m['rsi']}", delta=tech_ai.rsi_status)
            m4.metric("جهت‌گیری اجرایی", tech_ai.trade_bias)

            c_img, c_desc = st.columns([1.6, 1.1], gap="medium")
            
            with c_img:
                st.image(img_path, caption=f"نمودار تحلیل جامع {active_symbol} (ایچیموکو، EMA 20/50/200 و RSI)", use_container_width=True)

            with c_desc:
                st.markdown("###### 🛡️ سطوح کلیدی حمایت و مقاومت")
                sup_str = " | ".join([f"`{s:,.2f}`" for s in tech_ai.key_supports]) or "یافت نشد"
                res_str = " | ".join([f"`{r:,.2f}`" for r in tech_ai.key_resistances]) or "یافت نشد"
                
                st.markdown(f"- 🟢 **سطوح حمایت:** {sup_str}")
                st.markdown(f"- 🔴 **سطوح مقاومت:** {res_str}")
                
                st.markdown("---")
                st.markdown("###### ☁️ تحلیل ساختار ایچیموکو و میانگین‌ها")
                st.markdown(f"- **ایچیموکو:** {tech_ai.ichimoku_signal}")
                st.markdown(f"- **آرایش EMAها:** {tech_ai.ema_structure}")

                st.markdown("---")
                st.markdown("###### 💡 جمع‌بندی استراتژیک هوش مصنوعی")
                st.info(tech_ai.one_paragraph_summary)

