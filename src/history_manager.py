"""
traNavis - History & Database Manager
وظیفه: ثبت پیوسته گزارش‌ها و بازیابی پیشینه تاریخی برای پرامپت هوش مصنوعی
"""

import sqlite3
import json
from datetime import datetime
from typing import List, Dict, Any

DB_PATH = "tranavis_history.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT,
        macro_regime TEXT,
        risk_level TEXT,
        liquidity_divergence BOOLEAN,
        action_required BOOLEAN,
        summary TEXT,
        key_points TEXT,
        news_context TEXT
    )
    """)
    conn.commit()
    conn.close()

def save_report(assessment: Any, news_list: List[Dict[str, str]]):
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    points = getattr(assessment, 'key_takeaways', getattr(assessment, 'key_points', []))
    
    cursor.execute("""
    INSERT INTO reports (
        timestamp, macro_regime, risk_level, liquidity_divergence, 
        action_required, summary, key_points, news_context
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        assessment.macro_regime,
        assessment.risk_level,
        assessment.liquidity_divergence,
        assessment.action_required,
        assessment.one_minute_summary,
        json.dumps(points, ensure_ascii=False),
        json.dumps(news_list, ensure_ascii=False)
    ))
    conn.commit()
    conn.close()

def get_recent_reports_context(limit: int = 3) -> str:
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
    SELECT timestamp, macro_regime, risk_level, action_required, summary 
    FROM reports ORDER BY id DESC LIMIT ?
    """, (limit,))
    rows = cursor.fetchall()
    conn.close()
    
    if not rows:
        return "هیچ گزارش قبلی در تاریخچه سامانه ثبت نشده است (این اولین ارزیابی است)."
    
    lines = ["=== تاریخچه و روند گزارش‌های قبلی سامانه (Context) ==="]
    for r in reversed(rows):
        lines.append(
            f"[{r[0]}] رژیم: {r[1]} | ریسک: {r[2]} | اقدام: {'بله' if r[3] else 'خیر'}\n"
            f"خلاصه قبلی: {r[4]}\n---"
        )
    return "\n".join(lines)
