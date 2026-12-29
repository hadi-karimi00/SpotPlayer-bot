# ربات تبدیل سریع MP4

برای ویدیوهای معمولی بدون حفاظت با کدک سازگار با MP4. فایل‌های قفل‌شده و دیتابیس SpotPlayer پشتیبانی نمی‌شوند. FFmpeg با stream copy اجرا می‌شود و مرحلهٔ بررسی مجزای خروجی ندارد.

## راه‌اندازی روی لینوکس با Python 3.10 یا جدیدتر و FFmpeg به‌روز

در پوشه پروژه در Bash اجرا کنید. توکن BotFather را در ورودی مخفی وارد کنید.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m unittest
read -rs -p 'Bot token: ' BOT_TOKEN
export BOT_TOKEN
python main.py
```

برای ایموجی سفارشی پیش از اجرا متغیر EMOJI_ID را به شناسه عددی ایموجی مجاز ربات تنظیم کنید. پیش‌فرض ⚡ است. ظاهر دکمه‌های درون‌پیامی را برنامه تلگرام تعیین می‌کند.

با /start جدول اختیاری UTF-8 مانند names.csv بفرستید یا نام اصلی را نگه دارید. برای حفظ نام و کیفیت ویدیو، فایل را به صورت سند ارسال کنید. در حالت چندتایی پس از حداکثر ۲۰ فایل /end بزنید. سقف هر فایل ۲۰ میلیون بایت است. دکمهٔ لغو پیش از شروع پردازش نشست را حذف می‌کند.

دکمهٔ مدیریت مخصوص 6075131517 برای آمار و توقف یا بازگشایی نشست‌های جدید است. وضعیت و آمار با راه‌اندازی مجدد پاک می‌شوند. نشست غیرفعال پس از حدود ۳۰ دقیقه حذف می‌شود. فایل‌های موقت پس از پردازش حذف می‌شوند. پیام‌ها و فایل‌های داخل تلگرام باقی می‌مانند. برای میزبانی عمومی ربات را در محیط ایزوله و بدون دسترسی به فایل‌های شخصی اجرا کنید.

## نصب سریع روی Ubuntu 22.04، Ubuntu 24.04 یا Debian 12 با systemd

```bash
sudo apt-get update && sudo apt-get install -y git && if [ -d SpotPlayer-bot/.git ]; then git -C SpotPlayer-bot pull --ff-only; else git clone https://github.com/hadi-karimi00/SpotPlayer-bot.git; fi && sudo bash SpotPlayer-bot/install.sh
```

توکن هنگام نصب مخفیانه دریافت می‌شود. برای تغییر توکن یا افزودن EMOJI_ID فایل تنظیمات را ویرایش و سرویس را راه‌اندازی مجدد کنید.

```bash
sudoedit /etc/spotplayer-bot.env
sudo systemctl restart spotplayer-bot
sudo systemctl status spotplayer-bot
```

برای به‌روزرسانی از داخل پوشهٔ مخزن اجرا کنید.

```bash
git pull --ff-only && sudo bash install.sh
```
