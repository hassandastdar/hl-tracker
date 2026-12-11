# v79.3 — Termux (تست نهایی)

## ۱) تست آفلاین (بدون شبکه)
```
pkg install python -y
cd hl-live-v79.3-termux
python history_selftest.py && python trade_selftest.py && python position_selftest.py && python hourly_selftest.py
```
هر چهار باید `ALL OK` بدهند.

## ۲) بررسی فقط‌خواندنی API واقعی (هیچ سفارشی نمی‌رود)
```
python readonly_check.py 0xآدرس_حساب   # بهتر: حسابی که پوزیشن باز و سفارش باز دارد
```
همه‌ی خط‌ها باید ✅ باشند. ⚠️ اگر `openOrders` یا `positionValue` ❌ شد، سقف مواجهه Fail-closed می‌شود و هیچ ورودی نمی‌آید؛ پول واقعی ممنوع تا درست شود.

## ۳) فیلتر انتخاب (کامل ~۱٫۵ ساعت؛ سریع ~۱۴ دقیقه)
```
python termux_test.py roimini     # سریع
python termux_test.py roi         # کامل
python history_report.py          # رده‌بندی؛ python history_report.py verified
```

## ۴) اجرای زنده‌ی DRY (۵+ روز)
```
termux-wake-lock
TELEGRAM_TOKEN=... TELEGRAM_CHAT_ID=... sh termux_run.sh
```
معامله‌ی خودکار خاموش است (`TRADE_LIVE=0`). تا وقتی حسابی ≥۵ روز رأی نداشته باشد «تأییدشده» نیست و ورودی نمی‌گیرد؛ `/status` و `/trade` تعداد مجازها را نشان می‌دهند. فقط یک روش اجرا (Termux یا Render) را فعال نگه دار.

## ۵) پیش از پول واقعی (به‌ترتیب، هیچ‌کدام را رد نکن)
1. حداقل ۵ روز DRY و دیدن چند حساب در `/verified`.
2. کد امضا/ثبت سفارش با SDK هنوز روی Hyperliquid واقعی آزموده نشده: اول `TRADE_TESTNET=1 TRADE_LIVE=1` با کلید «API wallet» (فقط معامله، بدون برداشت) و یک حساب اختصاصی.
3. بعد mainnet با مبلغ خیلی کم (`TRADE_MAX_POS_PCT` کم) و `/trade on` دستی.
4. `/panic` را روی testnet امتحان کن (`/panic` سپس `/panic confirm`).
