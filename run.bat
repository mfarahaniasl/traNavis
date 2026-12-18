#!/bin/bash
set -e

# رفتن به پوشه اصلی پروژه
cd "$(dirname "$0")"

# ساخت محیط مجازی در صورت عدم وجود
if [ ! -d ".venv" ]; then
    echo "در حال ساخت محیط مجازی (.venv)..."
    python3 -m venv .venv
fi

# اجرای مستقیم استریم‌لیت با استفاده از مفسر خود محیط مجازی
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run src/app.py

