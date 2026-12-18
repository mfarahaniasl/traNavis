"""
traNavis - Robust Multi-Feed News Fetcher & Fast AI Digest
وظیفه: دریافت پایدار اخبار ۲۴ ساعت اخیر از منابع معتبر و تحلیل سریع فارسی پیامدها
"""

import os
import json
import feedparser
import urllib.request
from typing import List, Dict
from pydantic import BaseModel, Field
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# منابع معتبر، با آپدیت ثانیه‌ای و پایدار
RSS_FEEDS = {
    "کریپتو": "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "بلاکچین و دارایی دیجیتال": "https://cointelegraph.com/rss",
    "بازار جهانی و مکرو": "https://investing.com/rss/news_25.rss",
    "کریپتو و فین‌تک": "https://decrypt.co/feed",
}

class NewsTakeaway(BaseModel):
    id: int = Field(description="شناسه عددی خبر")
    impact: str = Field(description="یکی از گزینه‌ها: مثبت، منفی، ریسک، خنثی")
    takeaway: str = Field(description="یک جمله فارسی روان و تحلیلی درباره اثر خبر بر نقدینگی و روانشناسی بازار")

class NewsAnalysisBatch(BaseModel):
    items: List[NewsTakeaway]


def fetch_recent_headlines(max_items: int = 12) -> List[Dict[str, str]]:
    headlines = []
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) traNavis/1.0"}
    
    per_feed = max(2, max_items // len(RSS_FEEDS))
    
    for category, url in RSS_FEEDS.items():
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=6) as response:
                feed = feedparser.parse(response.read())
                
            count = 0
            for entry in feed.entries:
                if count >= per_feed:
                    break
                
                title = entry.get("title", "").strip()
                link = entry.get("link", "#")
                published = entry.get("published", "")
                
                if title:
                    headlines.append({
                        "category": category,
                        "title": title,
                        "link": link,
                        "published": published
                    })
                    count += 1
        except Exception:
            continue
            
    return headlines[:max_items]


def format_news_for_ai(headlines: List[Dict[str, str]]) -> str:
    if not headlines:
        return "خبر موثقی دریافت نشد."
    
    lines = ["=== رویدادها و تیترهای مهم ۲۴ ساعت اخیر ==="]
    for idx, h in enumerate(headlines, 1):
        lines.append(f"{idx}. [{h['category']}] {h['title']}")
    return "\n".join(lines)


def analyze_headlines_fast(headlines: List[Dict[str, str]]) -> List[Dict[str, str]]:
    if not headlines:
        return []
    
    api_key = os.getenv("GAPGPT_API_KEY")
    base_url = os.getenv("GAPGPT_BASE_URL", "https://api.gapgpt.ir/v1")
    
    if not api_key:
        return [{"id": i+1, "impact": "خنثی", "takeaway": "کلید GAPGPT_API_KEY تنظیم نشده است."} for i in range(len(headlines))]

    client = OpenAI(api_key=api_key, base_url=base_url)
    
    prompt_titles = "\n".join([f"{i+1}. [{h['category']}] {h['title']}" for i, h in enumerate(headlines)])
    
    prompt = f"""
تو یک تحلیلگر ارشد بازار کلان و استراتژیست معاملاتی هستی.
تیترهای انگلیسی زیر را بررسی کن و برای هر شماره:
1. برچسب اثر: یکی از کلمات (مثبت، منفی، ریسک، خنثی).
2. پیامد بازار: در حداکثر «یک جمله کوتاه و سلیس فارسی»، معنا و سیگنال مستقیم آن را برای نقدینگی و بازار بگو.

تیترها:
{prompt_titles}
"""
    try:
        completion = client.beta.chat.completions.parse(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are an elite financial strategist. Extract market implications in concise, fluent Persian."},
                {"role": "user", "content": prompt}
            ],
            response_format=NewsAnalysisBatch,
            temperature=0.2
        )
        parsed = completion.choices[0].message.parsed
        return [item.model_dump() for item in parsed.items]
    except Exception as e:
        return [{"id": i+1, "impact": "خنثی", "takeaway": f"خطا در تحلیل: {str(e)}"} for i in range(len(headlines))]

