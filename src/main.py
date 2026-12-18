"""
traNavis - Main Execution Pipeline
هسته مرکزی اجرای پایش هفتگی و تحلیل رژیم بازار با هوش مصنوعی
"""

import os
from datetime import datetime
from market_data import fetch_market_snapshot, format_snapshot_for_ai
from ai_reasoner import generate_macro_assessment


def ensure_reports_directory():
    """اطمینان از وجود پوشه ذخیره‌سازی گزارش‌ها"""
    if not os.path.exists("reports"):
        os.makedirs("reports")


def save_report_to_file(briefing, raw_data_summary: str, timestamp_str: str):
    """ذخیره گزارش ساختاریافته در قالب مارک‌داون برای مستندسازی تاریخی"""
    clean_time = timestamp_str.replace(":", "-").replace(" ", "_")
    filename = f"reports/traNavis_Briefing_{clean_time}.md"

    action_text = "بله (نیازمند بررسی پوزیشن)" if briefing.action_required else "خیر (حفظ پوزیشن و انضباط صبورانه)"
    divergence_text = "بله" if briefing.liquidity_divergence else "خیر"

    with open(filename, "w", encoding="utf-8") as f:
        f.write("# گزارش ناوبری کلان traNavis\n")
        f.write(f"تاریخ تحلیل: {timestamp_str}\n\n")
        f.write("## ۱. رژیم و وضعیت ریسک\n")
        f.write(f"- رژیم کلان: {briefing.macro_regime}\n")
        f.write(f"- سطح ریسک کلی: {briefing.risk_level}\n")
        f.write(f"- واگرایی نقدینگی: {divergence_text}\n")
        f.write(f"- نیاز به مداخله/اقدام معامله‌گر: {action_text}\n\n")
        f.write("## ۲. خلاصه مدیریتی (۱ دقیقه‌ای)\n")
        f.write(f"{briefing.one_minute_summary}\n\n")
        f.write("## ۳. استنتاج‌های کلیدی\n")
        points = getattr(briefing, 'key_takeaways', getattr(briefing, 'key_points', []))
        for point in points:
            f.write(f"- {point}\n")

        f.write("\n---\n")
        f.write("### پیوست داده‌های کمّی خام ورودی\n")
        f.write("```text\n")
        f.write(raw_data_summary + "\n")
        f.write("```\n")

    return filename



def run_pipeline():
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print("\n" + "=" * 60)
    print(f"🚀 در حال آغاز پایش ناوبری کلان traNavis | {now_str}")
    print("=" * 60)

    # گام اول: دریافت داده‌های زنده کمّی
    print("\n[۱/۳] در حال دریافت داده‌های زنده از بازارهای جهانی...")
    raw_snapshot = fetch_market_snapshot()
    raw_summary = format_snapshot_for_ai(raw_snapshot)
    print("✓ داده‌های بازار با موفقیت تجمیع شدند.")

    # گام دوم: تحلیل استنتاجی توسط هوش مصنوعی
    print("\n[۲/۳] در حال پردازش و استنتاج رژیم کلان توسط GapGPT...")
    try:
        assessment = generate_macro_assessment(raw_summary)
        print("✓ تحلیل استنتاجی ساختاریافته با موفقیت دریافت شد.")
    except Exception as e:
        print(f"❌ خطا در پردازش هوش مصنوعی: {e}")
        return

    # گام سوم: رندر داشبورد متنی ۱۰ دقیقه‌ای
    print("\n" + "=" * 60)
    print("📊 داشبورد ۱۰ دقیقه‌ای وضعیت بازار (traNavis Overview)")
    print("=" * 60)

    print(f"• رژیم حاکم بر بازار : {assessment.macro_regime}")
    print(f"• سطح ریسک سیستمی   : {assessment.risk_level}")
    print(f"• واگرایی در نقدینگی : {'بله' if assessment.liquidity_divergence else 'خیر'}")
    
    if assessment.action_required:
        print("• وضعیت اقدام        : ⚠️ نیاز به اقدام یا بازبینی پوزیشن‌ها")
    else:
        print("• وضعیت اقدام        : ✅ بدون نیاز به اقدام (حفظ انضباط و آرامش ذهنی)")

    print("\n📝 خلاصه اجرایی (Executive Briefing):")
    print(assessment.one_minute_summary)

    print("\n🔍 بینش‌های کلیدی:")
    points = getattr(assessment, 'key_takeaways', getattr(assessment, 'key_points', []))
    for pt in points:
        print(f"  - {pt}")

    # ذخیره‌سازی آرشیو
    ensure_reports_directory()
    saved_path = save_report_to_file(assessment, raw_summary, now_str)
    print("\n" + "-" * 60)
    print(f"📁 آرشیو این پایش در مسیر زیر ذخیره شد:\n   {saved_path}")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    run_pipeline()
