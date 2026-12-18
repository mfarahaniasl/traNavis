import os
import json
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field

# بارگذاری متغیرهای محیطی
load_dotenv()

api_key = os.getenv("GAPGPT_API_KEY")
base_url = os.getenv("GAPGPT_BASE_URL", "https://api.gapgpt.ir/v1")

if not api_key:
    raise ValueError("کلید GAPGPT_API_KEY در فایل .env یافت نشد.")

# کلاینت رسمی با آدرس گپ جی‌پی‌تی مقداردهی می‌شود
client = OpenAI(
    api_key=api_key,
    base_url=base_url
)

# ۱. ساختار داده تحلیلی داشبورد traNavis
class MacroBriefing(BaseModel):
    macro_regime: str = Field(description="رژیم کلان: مثلاً انقباض پایدار، انبساط نقدینگی، یا گذار شکننده")
    risk_level: str = Field(description="سطح ریسک ساختاری سیستم: Low, Moderate, Elevated, High")
    liquidity_divergence: bool = Field(description="آیا واگرایی نگران‌کننده‌ای میان جریان نقدینگی و قیمت هست؟")
    action_required: bool = Field(description="آیا اقدام و جابجایی سرمایه الزامی است؟ در ۹۰٪ مواقع False")
    one_minute_summary: str = Field(description="خلاصه مدیریتی وضعیت در حداکثر ۲ تا ۳ جمله کوتاه و بدون نویز")
    key_observations: list[str] = Field(description="۳ نکته کلیدی از داده‌های بررسی‌شده")


def generate_macro_assessment(market_raw_data: str) -> MacroBriefing:
    """
    تحلیل داده‌های هفتگی با مدل هوش مصنوعی از طریق GapGPT
    """
    system_prompt = (
        "شما ماژول استنتاج کلان در سامانه traNavis هستید. "
        "وظیفه شما ارزیابی داده‌های کلان برای یک سرمایه‌گذار بلندمدت، "
        "فیلتر کردن تمام هیجانات روزمره رسانه‌ای و بازار، و صدور نتیجه به فرمت JSON معتبر است. "
        "تنها به صورت JSON خام و دقیقاً مطابق ساختار خواسته‌شده پاسخ دهید."
    )

    prompt = f"""
داده‌های خام هفتگی بازار:
{market_raw_data}

لطفاً این داده‌ها را تحلیل کرده و دقیقاً در این ساختار JSON پاسخ دهید:
{{
  "macro_regime": "متن فارسی رژیم",
  "risk_level": "Low/Moderate/Elevated/High",
  "liquidity_divergence": false,
  "action_required": false,
  "one_minute_summary": "خلاصه در ۲ جمله",
  "key_observations": ["نکته ۱", "نکته ۲", "نکته ۳"]
}}
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",  # یا هر مدلی که در پلن گپ جی‌پی‌تی فعال دارید
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ],
        temperature=0.2
    )

    content = response.choices[0].message.content.strip()
    
    # حذف بک‌تیک‌های احتمالی markdown json
    if content.startswith("```json"):
        content = content[7:]
    if content.startswith("```"):
        content = content[3:]
    if content.endswith("```"):
        content = content[:-3]
        content = content.strip()

    # تبدیل متن به شیء اعتبارسنجی‌شده Pydantic
    parsed_json = json.loads(content)
    return MacroBriefing(**parsed_json)


if __name__ == "__main__":
    print("در حال تست اتصال به سرویس GapGPT API...")

    sample_data = """
    - Fed Funds Effective Rate: 5.33% (ثابت)
    - 10Y-2Y Treasury Spread: +0.18% (خروج آرام از وارونگی)
    - SPY Weekly Net Flow: -1.2B USD (خروج ملایم نقدینگی)
    - IBIT Weekly Net Flow: +420M USD (ورود جریان سرمایه)
    - VIX: 14.8 (آرامش نسبی در بازار سهام)
    - MOVE Index: 92 (نوسان کنترل‌شده در اوراق)
    """

try:
    report = generate_macro_assessment(sample_data)
    print("\n=== پاسخ دریافتی از GapGPT در traNavis ===")
    print(f"رژیم کلان: {report.macro_regime}")
    print(f"سطح ریسک: {report.risk_level}")
    print(f"واگرایی نقدینگی: {'بله' if report.liquidity_divergence else 'خیر'}")
    print(f"نیاز به اقدام: {'بله' if report.action_required else 'خیر (No Action)'}")
    print(f"\nخلاصه ۱ دقیقه‌ای:\n{report.one_minute_summary}")
    print("\nنکات کلیدی:")
    for obs in report.key_observations:
        print(f"- {obs}")

except Exception as e:
   print(f"\nخطا در اجرا: {e}")
