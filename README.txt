traNavis — راه‌اندازی سریع

1) نصب وابستگی‌ها:
   pip install -r requirements.txt

2) تنظیم کلید API:
   کپی .env.example به .env و قرار دادن GAPGPT_API_KEY واقعی در آن

3) اجرا:
   streamlit run src/app.py

فایل‌های داخل آرشیو:
- app.py (از app-(2).py — نسخه کامل داشبورد)
- technical_analyzer.py (از technical_analyzer-(5).py)
- rsi_indicators.py (از rsi_indicators-(3).py)
- ai_reasoner.py
- market_data.py (از market_data-(2).py)
- news_fetcher.py
- history_manager.py
- requirements.txt
- .env.example
