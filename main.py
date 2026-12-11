#!/usr/bin/env python3
"""
ردیاب تریدرهای پرسود Hyperliquid  →  اعلان تلگرام هنگام باز/بسته‌شدن پوزیشن Long یا Short

* فقط کتابخانه‌ی استاندارد پایتون (روی Termux، GitHub Actions و Render بدون نصب چیزی اجرا می‌شود)
* هر ۳۰ ثانیه (حالت RUN_LOOP=1) یا هر بار اجرا (حالت GitHub Actions) پوزیشن‌ها را با اسنپ‌شات قبلی مقایسه می‌کند
* فهرست تریدرها: لیدربرد رسمی Hyperliquid، فیلترشده تا ربات‌های مارکت‌میکر و حساب‌های شانسی/کوچک حذف شوند

تنظیمات (متغیر محیطی؛ همه اختیاری جز تلگرام):
  TELEGRAM_TOKEN, TELEGRAM_CHAT_ID (چند چت با کاما)
  TOP_N=50            تعداد تریدرهای دنبال‌شده
  HEARTBEAT_MIN=30    وقتی خرید/فروشی نیست، هر ۳۰ دقیقه پیام بی‌صدای «ربات زنده است» (۰ = خاموش، ۵ = هر بررسی)
  RANK_DAYS=90        بازه‌ی رتبه‌بندی به روز (سود، بازده و کیفیت معامله در همین بازه؛ از تاریخچه‌ی حساب و fills محاسبه می‌شود)
  MIN_ACCOUNT=100000  حداقل ارزش حساب (دلار)
  MIN_ROI=0.10        حداقل ROI در بازه‌ی RANK_DAYS (حداقل برای حذف نتایج ضعیف؛ خود ROI هم با وزن W_ROI در امتیاز می‌آید)
  MIN_HISTORY_DAYS=90 حداقل سابقه‌ی حساب (روز از اولین نقطه‌ی تاریخچه‌ی portfolio؛ نه لزوماً اولین معامله)
  POOL_SIZE=500       استخر اولیه (به‌طور مساوی از چهار فهرست لیدربرد: سود هفته، سود ماه، سود کل دوران، ROI ماه)
  STAGE2_SIZE=150     از بین بازمانده‌های مرحله‌ی ارزان (portfolio)، فقط این تعداد پرسودتر به مرحله‌ی گران (fills) می‌روند
  API_BUDGET=1000     سقف وزن درخواست‌های Info در دقیقه (سقف Hyperliquid ۱۲۰۰ برای هر IP است)
  REBUILD_BUDGET=600  سهم بازسازی فهرست از API_BUDGET؛ بقیه برای اسکن پوزیشن‌ها رزرو می‌ماند
  HOLD_GOOD_MIN=30 HOLD_COPY_FRAC=0.3 HOLD_MIN_N=10  (v56) میانه‌ی مدت نگهداری پوزیشن‌های بسته‌شده به‌صورت نرم داخل همان W_COPY می‌آید (فیلتر سخت نیست)
  CHEAP_SORT=quality  (v54) ترتیب ورود به مرحله‌ی fills: امتیاز ارزان کیفیت‌محور از portfolio (ROI، بازده÷افت، Sharpe، پایداری، تکانه‌ی ۳۰ روزه) به‌جای سود دلاری؛ pnl = روش قدیمی
  MIN_SHARPE=0 MIN_CONS=0  فیلترهای سخت اختیاری (۰ = خاموش)؛ RELAX_QS_FRAC=0.5 سقف شل‌شدن برای MIN_TOP
  FT_ADJ=0.15 FT_MIN_N=15 FT_EDGE_SCALE=0.02  نتیجه‌ی فوروارد-تست هر تریدر (میانگین خالص هر پوزیشن کاغذی) در بازسازی بعدی امتیاز را تا ±۱۵٪ تعدیل می‌کند؛ کمتر از FT_MIN_N پوزیشن = بدون تعدیل و بدون جریمه
  W_PNL=0.05 W_ROI=0.15 W_RISK=0.20 W_QUAL=0.20 W_SHARPE=0.15 W_CONS=0.15 W_COPY=0.10   وزن‌های امتیاز (v53؛ خودکار نرمال می‌شوند): سود دلاری · بازده TWR · بازده÷افت · کیفیت (Wilson win rate + PF) · Sharpe سالانه · پایداری (هفته/روز سودده) · کپی‌پذیری (سفارش/روز کمتر از MAX_ORD_DAY).
                      تعداد سفارش دیگر امتیاز نمی‌دهد؛ فقط ضریب اطمینان است (CONF_CLOSED) تا نمونه‌ی کوچک بالا نیاید.
  CONF_CLOSED=100     تعداد سفارش بسته‌ای که ضریب اطمینان به ۱ می‌رسد (کمتر از آن تا ۴۰٪ امتیاز کم می‌شود)
  RISK_PEN=0.4        جریمه‌ی نرم افت: امتیاز × (۱ − RISK_PEN × افت÷MAX_DD)؛ کسی که نزدیک خط حذف است پایین می‌آید
  DD_FLOOR=0.05       کف افت برای امتیاز (افت ۰ تا ۴٪ حاصل نمونه‌ی درشت است، نه ریسک واقعی)
  MIN_PNL=100000      حداقل سود دلاری بازه (تریدرهای ته‌لیست با سود ناچیز دنبال‌کردن ندارند)
  MIN_TRADES=60       حداقل تعداد سفارش (oid یکتا؛ نه fill) در همان بازه
  MIN_CLOSED=30       حداقل سفارش بسته‌کننده (برای معنادار بودن win rate/PF)
  MIN_ACTIVE_DAYS=10  حداقل تعداد روزهایی که تریدر در بازه معامله داشته (جلوگیری از «یک ضربه‌ی خوش‌شانس»)
  MAX_ORD_DAY=60      سقف سفارش در روز (v51: از ۵۰۰ به ۶۰؛ تأخیر اعلان برای پرمعامله‌ها لبه را می‌کشد): بیش از این تعداد سفارش در روز (ربات/مارکت‌میکر غیرقابل‌دنبال‌کردن) حذف؛ ملاک اصلیِ «پرمعامله‌ی کم‌ارزش» MIN_PNL_VOL است (۰ = خاموش)
  DD_TIERS=1          سقف افت وابسته به win rate در مرحله‌ی fills (۰ = فقط MAX_DD ثابت): win rate ≥ DD_WR_HI(0.60) → افت ≤ DD_HI(0.30)؛ ≥ DD_WR_MID(0.45) → ≤ DD_MID(0.35)؛ کمتر → ≤ MAX_DD(0.40). win rate بالا با افت بزرگ علامت خطر است (ضرر نگه‌داشتن)
  MIN_PNL_VOL=0.005   حداقل کارایی = سود realized (منهای کارمزد) ÷ حجم معامله‌ی همان بازه؛ پایین‌تر = پرگردش و کم‌ارزش و حذف (۰٫۵٪ پیش‌فرض؛ ۰ = خاموش). به تعداد سفارش کاری ندارد: تریدر خوب با سفارش‌های درشت می‌ماند، ریزمعامله‌گر کم‌بازده می‌رود
  FILLS_PAGES=3       حداکثر صفحه‌ی ۲۰۰۰تایی fill برای هر تریدر در مرحله‌ی ۲ (حداکثر ۵؛ API فقط ۱۰۰۰۰ fill اخیر را می‌دهد)
  ALLTIME_TRADES=0    نمایش تعداد کل معاملات تریدر از ابتدا (۰=خاموش؛ اسکن اولیه کندتر می‌شود)
  MIN_ALLTIME_PNL=100000  حداقل سود کل
  CONSIST_DAYS=30     سازگاری: سود تجمیعی همین‌قدر روز اخیر هم باید مثبت باشد (۰ = خاموش؛ بدون هزینه‌ی API)
  MAX_CONC=0.5        تمرکز سود: بزرگ‌ترین سفارش سودده حداکثر این سهم از کل سود سفارش‌های سودده (۰ = خاموش)
  MIN_WINRATE=0.35    حداقل درصد سفارش‌های بسته‌ی سودده (۰ = خاموش)
  MIN_PF=1.3          حداقل Profit Factor = مجموع سود ÷ مجموع زیان سفارش‌ها (۰ = خاموش)
                      آمار سفارش‌ها از fillهای همان بازه (چند صفحه) حساب می‌شود؛ با کمتر از MIN_CLOSED سفارش بسته تریدر رد می‌شود
  MAX_TURNOVER=100    حداکثر (حجم ماه اخیر ÷ ارزش حساب)؛ پیش‌فیلتر تقریبی (لیدربرد پنجره‌ی ۹۰ روزه ندارد)؛ مارکت‌میکرها عددهای بسیار بزرگ دارند
  MIN_NOTIONAL=10000  پوزیشن‌های کوچک‌تر از این (دلار) نادیده گرفته می‌شوند
  CHANGE_PCT=20       افزایش/کاهش سایز پوزیشن از این درصد به بعد اعلان می‌شود (v51: از ۵ به ۲۰)
  CHANGE_MIN_USD=25000  و فقط اگر اختلاف دلاری حداقل این مقدار باشد (v51)
  EXTRA_ADDRESSES=    آدرس‌های دلخواه برای دنبال‌کردن (با کاما)
  SCAN_EVERY=30       فاصله‌ی اسکن در حالت RUN_LOOP (ثانیه)
  LB_REFRESH_HOURS=12 هر چند ساعت فهرست تریدرها از لیدربرد بازسازی شود
  RUN_LOOP=1          اجرای دائمی (Render / Termux)
  PORT                (Render خودش می‌گذارد) سرور /health برای بیدار نگه‌داشتن سرویس رایگان
  SELF_PING=1         پینگ خودکار آدرس عمومی Render هر ۱۰ دقیقه (جلوگیری از خواب)
  ALERT_MODE=all      all = همه‌ی رویدادها با صدا · quiet = باز/افزایش بی‌صدا، بستن/کاهش با صدا · closes = فقط بستن/کاهش/معکوس
                      (در حالت حلقه با دستور /mode در تلگرام هم عوض می‌شود)
  FLOW=1              اعلان «جریان هم‌زمان» بین تریدرها (۰ = خاموش)
  FLOW_WINDOW_MIN=30  پنجره‌ی مقایسه‌ی سایز تجمیعی (دقیقه)
  FLOW_MIN_TRADERS=3  حداقل تعداد تریدر هم‌جهت برای اعلان خوشه‌ای
  FLOW_DROP_PCT=25    تغییر سایز تجمیعی یک ارز/جهت (٪) برای اعلان جریان
  FLOW_MIN_USD=200000 حداقل مبلغ جابه‌جاشده (دلار)
  FLOW_COOLDOWN_MIN=30 مکث اعلان تکراری برای هر ارز/جهت
  MAX_DD=0.40         سقف مطلق افت (و سقف مرحله‌ی ۱ که win rate هنوز معلوم نیست)؛ بیشینه‌ی (۱) افت شاخص time-weighted (بدون اثر واریز/برداشت) (۲) افت سود تجمیعی÷میانگین حساب (۳) افت سود realized از fills. تاریخچه‌ی ریزتر (ماه/هفته/روز) با درشت‌تر (کل دوران) ترکیب می‌شود. ۰ = خاموش
  MAX_CUR_DD=0.25     حداکثر افت «فعلی» از قله‌ی شاخص در بازه (تریدری که تازه بد شده)؛ ۰ = خاموش
  POS_CORR_MAX=0      (پیش‌فرض خاموش؛ پیشنهادی ۰٫۶) همبستگی «پوزیشن لحظه‌ای»: اگر بیش از این نسبت از ورودهای یک تریدر (ارز+سمت) در POS_CORR_WIN_MIN دقیقه با ورودِ تریدر بهتر هم‌زمان باشد (کپی‌کننده) یا با سمتِ مخالف (هج) کنار می‌رود (۰ = خاموش)
  POS_CORR_WIN_MIN=3  پنجره‌ی هم‌زمانی ورودها (دقیقه)
  POS_CORR_MIN_ENT=15 حداقل ورود برای سنجش (کمتر = داده‌ی ناکافی؛ کنار گذاشته نمی‌شود)
  MIN_TOP=30          حداقل تعداد تریدر فعال (۰ = خاموش). کمبود با شل‌کردن به‌ترتیبِ کم‌خطر: کیفیت/نمونه/سود‌به‌حجم/کم‌سفارش ← سابقه‌ی کم/افت زیاد/افت فعلی ← افت زیاد روی fills ← همبستگی. تریدر منفی، اسکالپر و HFT هرگز وارد نمی‌شود
  RELAX_MIN_DAYS=45 · RELAX_MAX_DD=0.6 · RELAX_CUR_DD=0.4 · BACKFILL_MAX=40  سقف‌های شل‌شدن
  RANK_MODE=formula   «winrate» = رتبه‌بندی بر اساس درصد موفقیت: امتیاز = حد پایین Wilson(۹۵٪) نرخ برد × ضریب اطمینان × جریمه‌ی افت؛ فیلترهای قبلی (سود مثبت، PF≥1.3، افت، اسکالپ…) سر جایشان می‌مانند
  ROI_CROSSCHECK=0    ۱ = تریدرِ «TWR ضعیف ولی ROI ساده ≥ MIN_ROI و سود ≥ MIN_PNL و سود ۳۰ روز مثبت» رد نمی‌شود؛ ROI او = ROI ساده × ROI_HAIRCUT (۰٫۵) حساب می‌شود، باید همه‌ی فیلترهای دیگر (افت، fills، PF…) را بگذراند و در /traders علامت می‌خورد. تجربی
  WEEK_GREEN=0        ۱ = سود ۷ روز اخیر هم باید منفی نباشد (فقط هنگام انتخاب؛ بررسی ساعتی با آن حذف نمی‌کند)
  MAX_ROI=0           سقف ROI (۴ = ۴۰۰٪)؛ تریدرِ بالاتر کنار می‌رود، حتی در شل‌شدن برای MIN_TOP (۰ = خاموش)
  MIN_SMOOTH=0        حداقل R² منحنی سود تجمعی (پیشنهادی ۰٫۶)؛ زیر آن «منحنی نامنظم» (در شل‌شدن تا نصف پذیرفته می‌شود). زیر ۲۰ روز داده سنجیده نمی‌شود
  CORR_MAX=0.85       اگر همبستگی سود روزانه‌ی دو تریدر از این بیشتر باشد (کپی‌کننده/هم‌استراتژی) یا منفیِ همین‌قدر (هج‌کننده‌ی هم) فقط رتبه‌ی بهتر می‌ماند (۰ = خاموش)
  AGE_VERIFY=1        سابقه‌ی واقعی از اولین fill (نه فقط اولین نقطه‌ی portfolio) برای نفرات برتر تأیید شود
  RECHECK_MIN=60      هر چند دقیقه سلامت تریدرهای فعلی (سود ۹۰ و ۳۰ روزه، افت، افت فعلی) دوباره سنجیده شود؛ ۰ = خاموش
  RECHECK_MAX_FRAC=0.4 اگر یک بررسی سلامت بیش از این نسبتِ فهرست فعال را یک‌جا رد کند (معمولاً داده‌ی ناقص API) هیچ‌کس حذف نمی‌شود و هشدار می‌آید (۰ = خاموش)
  RECHECK_STRIKES=2   چند بررسی پیاپیِ ناموفق تا حذف تریدر (از فهرست یا فقط تا بستن پوزیشن)
  FWD_TEST=1          فوروارد-تست: دنبال‌کردن کاغذی اعلان‌ها (ورود/خروج با قیمت میانی لحظه‌ی اعلان) + اندازه‌گیری بازده ۱/۴/۲۴ ساعته؛ دستور /ft
  FT_COST_BPS=12      هزینه‌ی فرضی رفت‌وبرگشت (کارمزد + لغزش) به نقطه‌ی پایه
  LIST_STALE_H=24     اگر فهرست تریدرها بیش از این ساعت به‌روز نشد هشدار تلگرام
  GIST_ID, GIST_TOKEN پشتیبان state روی یک Gist خصوصی (توکن با دسترسی gist)؛ بعد از ری‌استارت Render state برمی‌گردد
  GIST_FILE=state.json  BACKUP_MIN_INTERVAL=120 (ثانیه؛ فایل زنده)  BACKUP_ARCHIVE_INTERVAL=3600 (ثانیه؛ آرشیو زمان‌دار)
  STATE_MAX_AGE_H=6 (state قدیمی‌تر: پوزیشن‌ها دوباره مبنا می‌شوند)
  DRY_RUN=1           بدون تلگرام، پیام‌ها فقط چاپ شوند
  LIQ=1               هشدار نزدیک‌شدن پوزیشن بزرگِ تریدر به قیمت تصفیه (لیکوئید) (۰ = خاموش)
  LIQ_ALERT_PCT=5     هشدار وقتی فاصله‌ی قیمت فعلی تا تصفیه ≤ این درصد باشد
  LIQ_MIN_USD=100000  حداقل حجم پوزیشن برای هشدار تصفیه
  LIQ_COOLDOWN_MIN=60 فاصله‌ی تکرار هشدار تصفیه برای همان پوزیشن (دقیقه)
  DAILY_HOUR=9        ساعت خلاصه‌ی روزانه به وقت ایران (۰ تا ۲۳؛ -۱ = خاموش)
  AUTO_BAN_MIN_CLOSES=10  حذف خودکار تریدر بدعمل‌کرد: حداقل تعداد پوزیشن بسته‌شده‌ی ثبت‌شده (۰ = خاموش)
  AUTO_BAN_WINRATE=0.30  ... و win rate پایین‌تر از این + جمع نتیجه‌ی منفی
  FILLS_SWEEP=1       شبکه‌ی ایمنی بستن: هر FILLS_EVERY ثانیه fillهای تریدرها بررسی می‌شود و بستن کامل پوزیشن حتی بدون state/اسنپ‌شات اعلام می‌شود (۰ = خاموش)
  FILLS_EVERY=90      فاصله‌ی این بررسی (ثانیه)
  STATE_FILE=state.json
"""
VERSION = "v79.3"                                   # با هر بسته‌ی جدید بالا می‌رود؛ در /status و پیام شروع نشان داده می‌شود

import contextlib, hashlib, html, json, math, os, re, signal, sys, threading, time, urllib.error, urllib.parse, urllib.request
from bisect import bisect_left, bisect_right
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from datetime import datetime, timedelta, timezone

try:                                               # v75: ماژول معامله‌ی خودکار (پیش‌فرض DRY؛ trade.py را ببین)
    import trade
    trade.M = sys.modules[__name__]
except Exception as _e:
    trade = None
    print("trade module unavailable:", repr(_e), file=sys.stderr)

_NULL = contextlib.nullcontext()
LB_URL = "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard"
INFO_URL = "https://api.hyperliquid.xyz/info"


def _f(k, d):
    return float(os.getenv(k, d))


TOKEN = os.getenv("TELEGRAM_TOKEN", "").strip()
CHAT_IDS = [c.strip() for c in os.getenv("TELEGRAM_CHAT_ID", "").split(",") if c.strip()]
TOP_N = int(_f("TOP_N", 10))
ROI_CROSSCHECK = int(_f("ROI_CROSSCHECK", 1))     # ۱ = اگر TWR ضعیف است ولی ROI ساده (سود÷میانگین حساب) قبول، رد نکن؛ با ROI محافظه‌کارانه به مرحله‌ی بعد برو
ROI_HAIRCUT = _f("ROI_HAIRCUT", 0.5)             # ضریب محافظه‌کارانه روی ROI ساده برای تریدرهای «ROI مورد اختلاف»
WEEK_GREEN = int(_f("WEEK_GREEN", 0))             # ۱ = سود ۷ روز اخیر هم نباید منفی باشد
MAX_ROI = _f("MAX_ROI", 10)                       # سقف ROI بازه‌ی رتبه‌بندی (مثلاً ۴ = ۴۰۰٪)؛ بالاتر مشکوک به شانس/اهرم است (۰ = خاموش)
MIN_SMOOTH = _f("MIN_SMOOTH", 0.50)                 # حداقل R² منحنی سود تجمعی نسبت به خط صعودی (مثلاً ۰٫۶)؛ اسپایک/پرش رد می‌شود (۰ = خاموش)
RELAX_SMOOTH_FRAC = _f("RELAX_SMOOTH_FRAC", 0.5)   # در شل‌شدن برای MIN_TOP: R² تا این کسر از MIN_SMOOTH پذیرفته می‌شود
MIN_TOP = int(_f("MIN_TOP", 5))                 # حداقل تعداد تریدر فعال؛ اگر فیلترهای عادی کمتر دادند، شل‌ترین فیلترها به‌ترتیب کنار می‌روند (۰ = خاموش)
RELAX_MIN_DAYS = _f("RELAX_MIN_DAYS", 45)         # سقف شل‌شدن: حداقل سابقه‌ی حساب (روز)
RELAX_MIN_PF = _f("RELAX_MIN_PF", 1.3)             # v63: کف PF برای ردشده‌های نرم مرحله‌ی ۲ (قبلاً PF≈1.1 هم برمی‌گشت)
RELAX_MIN_PV = _f("RELAX_MIN_PV", 0.002)           # v63: کف سود÷حجم برای ردشده‌های نرم مرحله‌ی ۲
RELAX_MAX_DD = _f("RELAX_MAX_DD", 0.40)           # سقف شل‌شدن: افت حداکثر
RELAX_CUR_DD = _f("RELAX_CUR_DD", 0.40)           # سقف شل‌شدن: افت فعلی از قله
BACKFILL_MAX = int(_f("BACKFILL_MAX", 40))        # حداکثر نامزدِ اضافی که برای تکمیل فهرست fills‌شان تحلیل می‌شود
RANK_DAYS = int(_f("RANK_DAYS", 90))                # بازه‌ی رتبه‌بندی (روز)
MIN_ACCOUNT = _f("MIN_ACCOUNT", 100_000)
MIN_ROI = _f("MIN_ROI", 0.10)
MIN_HISTORY_DAYS = int(_f("MIN_HISTORY_DAYS", 90))
POOL_SIZE = int(_f("POOL_SIZE", 1500))
STAGE2_SIZE = int(_f("STAGE2_SIZE", 300))
API_BUDGET = int(_f("API_BUDGET", 1000))
REBUILD_BUDGET = int(_f("REBUILD_BUDGET", 600))
MAX_DD = _f("MAX_DD", 0.40)
DD_TIERS = os.getenv("DD_TIERS", "1") == "1"
DD_WR_HI, DD_WR_MID = _f("DD_WR_HI", 0.60), _f("DD_WR_MID", 0.45)
DD_HI, DD_MID = _f("DD_HI", 0.30), _f("DD_MID", 0.35)


def dd_cap(wr):
    """سقف افت بر حسب win rate (فقط مرحله‌ی ۲؛ هیچ‌وقت از MAX_DD بیشتر نمی‌شود)"""
    if MAX_DD <= 0:
        return 0.0
    if not DD_TIERS:
        return MAX_DD
    if wr >= DD_WR_HI:
        return min(DD_HI, MAX_DD)
    if wr >= DD_WR_MID:
        return min(DD_MID, MAX_DD)
    return MAX_DD

LIST_STALE_H = _f("LIST_STALE_H", 24)
GIST_ID = os.getenv("GIST_ID", "").strip()
GIST_TOKEN = os.getenv("GIST_TOKEN", "").strip()
GIST_FILE = os.getenv("GIST_FILE", "state.json")
GIST_API = os.getenv("GIST_API", "https://api.github.com").rstrip("/")
BACKUP_EVERY = _f("BACKUP_MIN_INTERVAL", 120)
BACKUP_ARCHIVE_EVERY = _f("BACKUP_ARCHIVE_INTERVAL", 3600)
STATE_MAX_AGE_H = _f("STATE_MAX_AGE_H", 6)
BACKUP_ON = bool(GIST_ID and GIST_TOKEN)
ADDR_RE = re.compile(r"^0x[0-9a-f]{40}$")
FLOW_ON = os.getenv("FLOW", "1") == "1"
FLOW_WINDOW = _f("FLOW_WINDOW_MIN", 30) * 60
FLOW_MIN_TRADERS = int(_f("FLOW_MIN_TRADERS", 3))
FLOW_DROP_PCT = _f("FLOW_DROP_PCT", 25)
FLOW_MIN_USD = _f("FLOW_MIN_USD", 200_000)
FLOW_COOLDOWN = _f("FLOW_COOLDOWN_MIN", 30) * 60
ALERT_MODE = os.getenv("ALERT_MODE", "all").strip().lower()
MODES = {"all": "همه‌ی رویدادها با صدا",
         "quiet": "باز شدن/افزایش بی‌صدا · بستن/کاهش با صدا",
         "closes": "فقط بستن/کاهش/معکوس (باز شدن و افزایش پنهان)"}
QUIET_KINDS = {"OPEN", "ADD"}
BG = os.getenv("RUN_LOOP", "0") == "1"            # بازسازی فهرست در پس‌زمینه (فقط حالت حلقه)
W_PNL = _f("W_PNL", 0.05)
W_ROI = _f("W_ROI", 0.15)
W_RISK = _f("W_RISK", 0.20)
W_QUAL = _f("W_QUAL", 0.20)
W_SHARPE = _f("W_SHARPE", 0.15)                    # نسبت شارپ سالانه‌ی بازده روزانه (Hyperdash)
W_CONS = _f("W_CONS", 0.15)                        # پایداری: سهم هفته‌ها/روزهای سودده (AlphaYou)
MIN_SHARPE = _f("MIN_SHARPE", 1.0)                   # فیلتر سخت: حداقل Sharpe سالانه‌ی بازه‌ی رتبه‌بندی (۰ = خاموش؛ سری کوتاه‌تر از ۱۴ روز Sharpe ندارد و با فیلتر روشن رد می‌شود)
MIN_CONS = _f("MIN_CONS", 0.55)                       # فیلتر سخت: حداقل پایداری ۰..۱ (۰ = خاموش)
RELAX_QS_FRAC = _f("RELAX_QS_FRAC", 0.5)           # در شل‌شدن برای MIN_TOP: Sharpe/پایداری تا این کسر از حد پذیرفته می‌شود
CHEAP_SORT = os.getenv("CHEAP_SORT", "quality").strip().lower()   # برش مرحله‌ی ۲: quality = امتیاز ارزان کیفیت‌محور (از portfolio)؛ pnl = روش قدیمی (سود دلاری)
FT_ADJ = _f("FT_ADJ", 0.15)                        # حداکثر تعدیل امتیاز از نتیجه‌ی فوروارد-تست (±۱۵٪)؛ ۰ = خاموش
FT_MIN_N = int(_f("FT_MIN_N", 15))                 # حداقل پوزیشن کاغذیِ بسته‌شده برای اینکه نتیجه‌ی فوروارد یک تریدر در امتیاز بیاید (تعدیل در ۲×این مقدار = ۳۰ پوزیشن به اوج می‌رسد)
FT_EDGE_SCALE = _f("FT_EDGE_SCALE", 0.02)          # میانگین خالص هر پوزیشن که تعدیل کامل می‌دهد (۰٫۰۲ = ۲٪)
HOLD_GOOD_MIN = _f("HOLD_GOOD_MIN", 30)                # میانه‌ی مدت نگهداری (دقیقه) که کپی‌پذیری مدت را کامل می‌کند؛ کوتاه‌تر = نسبتاً کمتر
HOLD_COPY_FRAC = _f("HOLD_COPY_FRAC", 0.3)           # سهم مدت نگهداری در همان W_COPY (۰ = فقط سفارش در روز؛ فیلتر سخت نیست و وزن جدید اضافه نمی‌کند)
HOLD_MIN_N = int(_f("HOLD_MIN_N", 10))               # حداقل پوزیشن بسته‌شده‌ی قابل‌سنجش برای اینکه مدت نگهداری در امتیاز بیاید
FT_DELAY_CLIP = 500.0                              # سقف قدرمطلق هر نمونه‌ی تأخیر ورود (bps)؛ جلوی نمونه‌های پرت (مثلاً بعد از ری‌استارت) را می‌گیرد
DELAY = {}                                         # addr -> [n, جمع|فاصله|, جمع فاصله‌ی جهت‌دار, تعداد نامطلوب]؛ پیش از هر بازسازی از state پر می‌شود
FT_EDGE = {}                                       # addr -> (n, میانگین خالص)؛ پیش از هر بازسازی از state پر می‌شود
W_COPY = _f("W_COPY", 0.10)                        # کپی‌پذیری: کم‌بودن سفارش در روز = شبیه بات/مارکت‌میکر نیست (JoinEm)
CONF_CLOSED = _f("CONF_CLOSED", 100)
RANK_MODE = os.getenv("RANK_MODE", "formula").strip().lower()   # formula = ترکیب سود/ROI/ریسک/کیفیت؛ winrate = رتبه‌بندی بر اساس درصد موفقیت (Wilson)
RISK_PEN = _f("RISK_PEN", 0.4)
DD_FLOOR = _f("DD_FLOOR", 0.05)
MAX_CUR_DD = _f("MAX_CUR_DD", 0.25)
MIN_PNL = _f("MIN_PNL", 30000)
TWR_SANE = _f("TWR_SANE", 10)                  # v58: TWR بالاتر از این (۱۰ = ۱۰۰۰٪)، منفی با سود مثبت، یا فروپاشیِ شاخص = محاسبه‌ی خراب؛ جایش ROI ساده×ROI_HAIRCUT و افت دلاری می‌نشیند
MIN_AVG_AV = _f("MIN_AVG_AV", 50_000)             # v57: میانگین ارزش حساب در بازه‌ی رتبه‌بندی (نه فقط حسابِ فعلی)؛ حسابی که از ~۱۰k به ۱۰۰k+ رسیده «حساب کوچکِ شانسی» است (۰ = خاموش)
MAX_WR = _f("MAX_WR", 0.92)                       # v57: win rate بالاتر از این در سفارش‌های بسته‌شده = الگوی «ضرر را نمی‌بندد» (بدون شل‌شدن؛ ۰ = خاموش)
MAX_PF = _f("MAX_PF", 20)                         # v57: PF بالاتر از این غیرواقعی است (ضررها بسته نمی‌شوند)؛ ۰ = خاموش
MAX_LB_ROI = _f("MAX_LB_ROI", 3.0)                # v57: فقط برای منبع «برترین ROI ماه» در ساخت استخر: ROI ماهانه‌ی بالاتر (۳ = ۳۰۰٪) وارد استخر نمی‌شود (۰ = خاموش)
MIN_TRADES = int(_f("MIN_TRADES", 60))
MIN_ACTIVE_DAYS = int(_f("MIN_ACTIVE_DAYS", 10))
MAX_ORD_DAY = _f("MAX_ORD_DAY", 30)
MAX_VALID_DD = _f("MAX_VALID_DD", 1.0)                 # v77.1: افت بیش از این (۱۰۰٪) محاسبه‌ی نامعتبر است (INVALID_DD) و حساب هرگز شل نمی‌شود (۰ = خاموش)
MAX_LOSS_X = _f("MAX_LOSS_X", 12.0)                    # v77.2: بدترین ضررِ یک پوزیشن ÷ میانگین ضرر پوزیشن‌ها؛ بیشتر = یک ضرر بزرگ پشت ضررهای ریز (۰ = خاموش)
MAX_LOSS_GP = _f("MAX_LOSS_GP", 0.35)                  # v77.2: بدترین ضرر ÷ مجموع سود پوزیشن‌های برنده (۰ = خاموش)
MAX_HOLD_X = _f("MAX_HOLD_X", 4.0)                     # v77.2: میانه‌ی مدت نگهداری بازنده‌ها ÷ برنده‌ها؛ بیشتر = ضرر را نمی‌بندد (۰ = خاموش)
SHARPE_CAP = _f("SHARPE_CAP", 5.0)                     # v77.1: Sharpe بالاتر از این در امتیاز یکسان شمرده می‌شود (نمایش دست‌نخورده)؛ ۰ = بدون سقف
MAX_UNREAL_DD = _f("MAX_UNREAL_DD", 0.15)              # v77.1: زیان باز (unrealized) فعلی ÷ ارزش حساب بیش از این = رد (عکس لحظه‌ای؛ ۰ = خاموش)
MIN_LIVE_AV = _f("MIN_LIVE_AV", 100_000)                # v79.1: حداقل ارزش «زنده»ی حساب (clearinghouseState در لحظه‌ی بازسازی)؛ الزامی، Fail-closed و هرگز شل نمی‌شود (۰ = خاموش)
TRADE_REQUIRE_VERIFIED = os.getenv("TRADE_REQUIRE_VERIFIED", "1") == "1"   # v79.3: معامله‌ی خودکار فقط برای حساب‌های «تأییدشده‌ی تاریخچه»؛ ردیابی/اعلان برای همه می‌ماند
HIST_MAX_STALE_DAYS = int(_f("HIST_MAX_STALE_DAYS", 2))     # v79.3: آخرین رأی تأییدشده‌ها نباید قدیمی‌تر از این باشد
REJECT_PARTIAL = os.getenv("REJECT_PARTIAL", "1") == "1"   # v79.2: fills ناقص (truncated) = شاخص‌های ضرر پوزیشن قطعی نیستند؛ با فیلتر ضرر روشن، حساب رد می‌شود و هرگز شل نمی‌شود (۰ = خاموش)
MIN_PNL_VOL = _f("MIN_PNL_VOL", 0.002)
MIN_PAYOFF = _f("MIN_PAYOFF", 0.8)                 # v64: حداقل نسبت «میانگین سود ÷ میانگین ضرر» هر معامله = PF×(1−WR)÷WR؛ زیر آن = بردهای زیاد با ضررهای بزرگ‌تر (الگوی خطرناک)، بدون شل‌شدن (۰ = خاموش)
FILLS_PAGES = max(1, min(int(_f("FILLS_PAGES", 3)), 10))     # v79.3: سقف ۱۰ صفحه (قبلاً ۵) برای دریافت کامل‌تر؛ هر صفحه ≈ ۲۰ وزن API
CORR_MAX = _f("CORR_MAX", 0.85)
CORR_MIN_DAYS = 20
POS_CORR_MAX = _f("POS_CORR_MAX", 0.6)          # پیش‌فرض خاموش: روی داده‌ی واقعی هنوز تأیید نشده؛ برای روشن‌کردن ۰٫۶ بگذار
POS_CORR_WIN = _f("POS_CORR_WIN_MIN", 3) * 60_000
POS_CORR_MIN_ENT = int(_f("POS_CORR_MIN_ENT", 15))
AGE_VERIFY = os.getenv("AGE_VERIFY", "1") == "1"
RECHECK_MIN = _f("RECHECK_MIN", 60)
RECHECK_STRIKES = max(1, int(_f("RECHECK_STRIKES", 2)))
RECHECK_MAX_FRAC = _f("RECHECK_MAX_FRAC", 0.4)
FT_ON = os.getenv("FWD_TEST", "1") == "1"
FT_COST = _f("FT_COST_BPS", 12) / 10000
FT_HOURS = (1, 4, 24)
FT_WINDOWS_DAYS = (30, 60, 90)
FT_EVERY = _f("FT_EVERY", 120)
FT_LATE = 1800                                     # اندازه‌گیری افق‌ها بیش از ۳۰ دقیقه دیرتر از موعد معتبر نیست
FT_MAX_HOLD_D = 14
DAY_MS = 86_400_000
CONSIST_DAYS = int(_f("CONSIST_DAYS", 30))
MAX_CONC = _f("MAX_CONC", 0.5)
MIN_WINRATE = _f("MIN_WINRATE", 0.35)
MIN_PF = _f("MIN_PF", 1.5)
MIN_CLOSED = int(_f("MIN_CLOSED", 30))            # حداقل سفارش بسته‌کننده؛ کمتر از آن آمار کیفیت معنادار نیست
ALLTIME_TRADES = int(_f("ALLTIME_TRADES", 0))       # ۱=شمارش کل معاملات از ابتدا، ۰=خاموش
ALLTIME_CAP = 10000                               # API فقط ۱۰۰۰۰ fill اخیر را می‌دهد (۵ صفحه‌ی ۲۰۰۰تایی)
MIN_ALLTIME_PNL = _f("MIN_ALLTIME_PNL", 50000)
MAX_TURNOVER = _f("MAX_TURNOVER", 100)
MIN_NOTIONAL = _f("MIN_NOTIONAL", 10_000)
CHANGE_PCT = _f("CHANGE_PCT", 20)
CHANGE_MIN_USD = _f("CHANGE_MIN_USD", 25_000)      # افزایش/کاهش با اختلاف دلاریِ کمتر از این اعلان نمی‌شود (۰ = خاموش)؛ بستن/باز/معکوس بی‌تأثیر
EXTRA = [a.strip().lower() for a in os.getenv("EXTRA_ADDRESSES", "").split(",") if a.strip()]
SCAN_EVERY = int(_f("SCAN_EVERY", 30))
DROPPED_SCAN_EVERY = max(1, int(_f("DROPPED_SCAN_EVERY", 3)))   # v76: تریدرِ «فقط تا بستن» هر N اسکن یک‌بار چک می‌شود (۱ = همیشه)؛ اگر سهم معامله دارد همیشه
HOURLY_MIN = _f("HOURLY_MIN", 60)                 # گزارش روند لانگ/شورت تریدرهای برتر، هر چند دقیقه (۰ = خاموش)
HOURLY_TOP = int(_f("HOURLY_TOP", 20))            # تعداد تریدر برتر در گزارش
HOURLY_RANK_W = max(_f("HOURLY_RANK_W", 2.0), 1.0)   # وزن رتبه‌ی ۱ نسبت به آخرین رتبه‌ی گزارش (خطی؛ ۱ = همه یکسان)
HOURLY_MIN_USD = _f("HOURLY_MIN_USD", -1)         # پوزیشن کوچک‌تر از این در گزارش حساب نمی‌شود (-1 = همان MIN_NOTIONAL؛ ۰ = همه)
HOURLY_CAP_PCT = min(max(_f("HOURLY_CAP_PCT", 30), 0), 100)   # سقف سهم هر تریدر (٪) از کل وزن گزارش روند؛ بیشتر از آن کوچک می‌شود تا یک نفر «اجماع» را نسازد (۰ = خاموش)
HOURLY_BIAS = min(max(_f("HOURLY_BIAS", 55), 50), 100)   # سهم (٪) لازم برای «غلبه‌ی لانگ/شورت»؛ ۵۵ یعنی ≥۵۵٪ لانگ یا ≤۴۵٪
HOURLY_MIN_N = int(_f("HOURLY_MIN_N", 8))          # کمتر از این تعداد تریدر داخل فهرست: گزارش هشدار «نمونه کوچک» می‌دهد و جهت‌گیری نشان نمی‌دهد
DROPPED_CLOSE_ONLY = os.getenv("DROPPED_CLOSE_ONLY", "1") == "1"   # تریدر «خارج از فهرست» فقط بستن/معکوس اعلان می‌دهد (۰ = همه‌ی رویدادها)
REBUILD_MIN_KEEP = _f("REBUILD_MIN_KEEP", 0.5)    # بازسازی‌ای که کمتر از این نسبتِ فهرست قبلی را برگرداند (یا پر از خطای API باشد) اعمال نمی‌شود؛ ۰ = خاموش
HOURLY_HIST = max(int(_f("HOURLY_HIST", 6)), 1)   # تعداد گزارش‌های اخیر که برای روند چندساعته نگه داشته می‌شود
HEARTBEAT_MIN = _f("HEARTBEAT_MIN", 30)          # وقتی رویدادی نیست، هر چند دقیقه «ربات زنده است» (۰ = خاموش)
LB_REFRESH_H = _f("LB_REFRESH_HOURS", 12)
LIQ_ON = os.getenv("LIQ", "1") == "1"
LIQ_PCT = _f("LIQ_ALERT_PCT", 5)
LIQ_MIN_USD = _f("LIQ_MIN_USD", 100_000)
LIQ_COOLDOWN = _f("LIQ_COOLDOWN_MIN", 60) * 60
DAILY_HOUR = int(_f("DAILY_HOUR", 9))                # ساعت خلاصه‌ی روزانه (وقت ایران)؛ -1 = خاموش
AUTO_BAN_MIN = int(_f("AUTO_BAN_MIN_CLOSES", 10))    # ۰ = خاموش
AUTO_BAN_WR = _f("AUTO_BAN_WINRATE", 0.30)
LOG_KEEP_S = 24 * 3600
FILLS_SWEEP = os.getenv("FILLS_SWEEP", "1") == "1"
FILLS_EVERY = _f("FILLS_EVERY", 90)
DRY_RUN = os.getenv("DRY_RUN", "0") == "1"
STATE_FILE = os.getenv("STATE_FILE", "state.json")


# ------------------------------------------------------------------ HTTP
def _req(url, data=None, timeout=30, tries=4):
    body = json.dumps(data).encode() if data is not None else None
    hdr = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, data=body, headers=hdr)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            last = e
            if 400 <= e.code < 500 and e.code not in (408, 425, 429):
                raise                                  # خطای دائمی (مثلاً ۴۰۰ تلگرام: متن نامعتبر)؛ تکرارش فقط اسکن را معطل می‌کند
            if e.code == 429 and url == INFO_URL:
                LIMITER.penalize(20)
            time.sleep(12 if e.code == 429 else 2 * (k + 1))
        except Exception as e:
            last = e
            time.sleep(2 * (k + 1))
    raise last


def get_json(url, timeout=90):
    return _req(url, None, timeout=timeout)


def post_json(url, data, timeout=30, tries=4):
    return _req(url, data, timeout=timeout, tries=tries)


class Limiter:
    """پنجره‌ی لغزان ۶۰ ثانیه‌ای از وزن درخواست‌ها. thread جدا سقف Hyperliquid را دور نمی‌زند؛
    پس همه‌ی درخواست‌های Info از این صف رد می‌شوند. هر درخواست تا آزاد شدن وزن صبر می‌کند."""
    def __init__(self):
        self.lock, self.ev, self.until = threading.Lock(), deque(), 0.0

    def _used(self, now):
        while self.ev and self.ev[0][0] < now - 60:
            self.ev.popleft()
        return sum(w for _, w in self.ev)

    def acquire(self, w, cap):
        while True:
            with self.lock:
                now = time.time()
                if now >= self.until and self._used(now) + w <= cap:
                    self.ev.append((now, w))
                    return
                wait = max(self.until - now, (self.ev[0][0] + 60 - now) if self.ev else 0.5, 0.2)
            time.sleep(min(wait, 5))

    def charge(self, w):
        if w > 0:
            with self.lock:
                self.ev.append((time.time(), w))

    def penalize(self, secs):
        with self.lock:
            self.until = max(self.until, time.time() + secs)


LIMITER = Limiter()
_ctx = threading.local()                           # _ctx.rebuild=True فقط در thread بازسازی (سقف کمتر؛ اسکن همیشه جا دارد)
LIGHT = {"clearinghouseState", "l2Book", "allMids", "orderStatus", "spotClearinghouseState"}   # وزن ۲؛ بقیه ۲۰
PER20 = {"userFills", "userFillsByTime", "historicalOrders", "userFunding"}                       # +۱ به‌ازای هر ۲۰ آیتم


def info(data, timeout=30, tries=4):
    t = data.get("type")
    cap = REBUILD_BUDGET if getattr(_ctx, "rebuild", False) else API_BUDGET
    LIMITER.acquire(2 if t in LIGHT else 20, cap)
    r = post_json(INFO_URL, data, timeout=timeout, tries=tries)
    if t in PER20 and isinstance(r, list):
        LIMITER.charge(len(r) // 20)
    return r


# ------------------------------------------------------------------ telegram
def send(text, chats=None, silent=False):
    """True فقط اگر حداقل به یک چت تحویل شد (یا DRY_RUN=1)"""
    chats = chats or CHAT_IDS
    if DRY_RUN or not TOKEN or not chats:
        print(text, "\n")
        if not DRY_RUN:
            print("!!! TELEGRAM_TOKEN یا TELEGRAM_CHAT_ID تنظیم نشده", file=sys.stderr)
        return DRY_RUN
    parts, cur = [], ""
    blocks = text.split("\n\n")
    for b in blocks:
        for line in ([b] if len(b) < 3900 else b.split("\n")):
            if len(line) > 3900:                        # v69: یک خط بدون newline بالای حد تلگرام؛ تکه‌تکه می‌شود
                if cur:
                    parts.append(cur.rstrip())
                    cur = ""
                parts += [line[i:i + 3800] for i in range(0, len(line), 3800)]
                continue
            if cur and len(cur) + len(line) + 2 > 3900:
                parts.append(cur.rstrip())
                cur = ""
            cur += line + ("\n\n" if line is b else "\n")
    if cur.strip():
        parts.append(cur.rstrip())
    ok = False
    for chat in chats:
        for p in parts:
            try:
                post_json(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                          {"chat_id": chat, "text": p, "parse_mode": "HTML",
                           "disable_web_page_preview": True, "disable_notification": silent})
                ok = True
            except Exception as e:
                print("telegram error:", repr(e), file=sys.stderr)
                if getattr(e, "code", None) == 400:       # HTML نامعتبر (مثلاً «<» خام): به‌جای گم‌شدن پیام، بدون قالب بفرست
                    try:
                        post_json(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                                  {"chat_id": chat, "text": html.unescape(re.sub(r"</?[a-zA-Z][^>]*>", "", p)),
                                   "disable_web_page_preview": True, "disable_notification": silent})
                        ok = True
                    except Exception as e2:
                        print("telegram plain retry failed:", repr(e2), file=sys.stderr)
    return ok


# ------------------------------------------------------------------ leaderboard


def fid(f):
    """شناسه‌ی یکتای fill: tid؛ اگر نبود ترکیب hash/oid/time/sz/px."""
    if f.get("tid") is not None:
        return str(f["tid"])
    return f"{f.get('hash')}:{f.get('oid')}:{f.get('time')}:{f.get('sz')}:{f.get('px')}"


def _order_key(f):
    """شناسه‌ی سفارش؛ در نبود oid از hash و در نبود هر دو از شناسه‌ی fill استفاده می‌کند."""
    oid = f.get("oid")
    if oid is not None:
        return str(oid)
    h = f.get("hash")
    if h is not None:
        return str(h)
    return fid(f)


def fetch_fills(addr, since_ms):
    """fillهای addr از since_ms تا الان، چند صفحه‌ی ۲۰۰۰تایی (صعودی). (fills، truncated)
    truncated=True یعنی به سقف FILLS_PAGES رسیدیم یا تریدر آشکارا اسکالپر بود و ادامه ندادیم؛ پس شمارش «حداقل» است."""
    out, seen, oids, start, trunc = [], set(), set(), int(since_ms), False
    for pg in range(FILLS_PAGES):
        fl = info({"type": "userFillsByTime", "user": addr, "startTime": start})
        if not isinstance(fl, list) or not fl:
            break
        for f in fl:
            k = fid(f)
            if k not in seen:
                seen.add(k)
                out.append(f)
                oids.add(_order_key(f))
        if len(fl) < 2000:
            break
        last = int(fl[-1]["time"])
        if pg == FILLS_PAGES - 1:
            trunc = True
            break
        span = max((last - max(int(out[0]["time"]), since_ms)) / DAY_MS, 1.0)
        if MAX_ORD_DAY > 0 and len(oids) >= 300 and len(oids) / span > 2 * MAX_ORD_DAY:
            trunc = True                                  # آشکارا اسکالپر؛ صفحه‌ی بیشتر هزینه‌ی بی‌فایده است
            break
        start = last if last > start else start + 1
    return out, trunc


def wilson_lb(wins, n, z=1.64):
    """حد پایین بازه‌ی اطمینان Wilson برای نسبت برد؛ نمونه‌ی کوچک را خودکار تنبیه می‌کند"""
    if n <= 0:
        return 0.0
    p, den = wins / n, 1 + z * z / n
    return max((p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / den, 0.0)


def _entry_side(f):
    """اگر fill یک «ورود» (باز کردن/معکوس‌کردن) باشد: 'L' یا 'S'؛ وگرنه None. اسپات حساب نمی‌شود."""
    c = f.get("coin") or ""
    if not c or c.startswith("@") or "/" in c:
        return None
    d = str(f.get("dir", "")).lower()
    if ">" in d:                                     # معکوس‌شدن: سمت جدید بعد از «>»
        d = d.split(">")[-1]
        return "L" if "long" in d else ("S" if "short" in d else None)
    if d.startswith("open"):
        return "L" if "long" in d else ("S" if "short" in d else None)
    return None


def analyze_fills(addr, since_ms):
    """آمار سفارش‌های بازه از fillهای چند صفحه. سفارش = oid یکتا؛ سودش = مجموع closedPnl منهای کارمزد.
    فقط سفارش‌های بسته‌کننده (closedPnl≠0 یا dir=Close) در win rate/PF/تمرکز می‌آیند.
    dict: n، closed، wr، wilson، pf، conc، cap، rate (سفارش در روز)، active_days، dd_usd (افت سود realized)، vol (حجم دلاری)، pv (سود realized÷حجم)"""
    fl, trunc = fetch_fills(addr, since_ms)
    fl = [f for f in fl if int(f.get("time") or 0) >= since_ms]
    fl.sort(key=lambda f: int(f.get("time") or 0))
    orders, days, cum, peak, dd, vol = {}, set(), 0.0, 0.0, 0.0, 0.0
    ent, ent_oid = {}, set()                          # ورودها: (ارز، سمت) -> زمان‌ها؛ هر سفارش یک‌بار
    for f in fl:
        t = int(f.get("time") or 0)
        e_side = _entry_side(f)
        if e_side and f.get("oid", f.get("hash")) not in ent_oid:
            ent_oid.add(f.get("oid", f.get("hash")))
            ent.setdefault((f.get("coin"), e_side), []).append(t)
        cp, fee = float(f.get("closedPnl") or 0), float(f.get("fee") or 0)
        o = orders.setdefault(_order_key(f), [0.0, False])
        o[0] += cp - fee
        if cp != 0 or "close" in str(f.get("dir", "")).lower():
            o[1] = True
        days.add(t // DAY_MS)
        try:
            vol += abs(float(f.get("px") or 0) * float(f.get("sz") or 0))
        except (TypeError, ValueError):
            pass
        cum += cp - fee
        peak = max(peak, cum)
        dd = max(dd, peak - cum)
    res = [v[0] for v in orders.values() if v[1]]
    wins, losses = [x for x in res if x > 0], [-x for x in res if x < 0]
    gp, gl = sum(wins), sum(losses)
    holds, opened, eppnl, eps_ = [], {}, {}, []                              # مدت نگهداری پوزیشن‌های کامل‌بسته‌شده (فقط اگر باز شدنشان داخل بازه دیده شده)
    for f in fl:
        try:
            coin, t = f.get("coin"), int(f.get("time") or 0)
            st0, sz = float(f.get("startPosition") or 0), float(f.get("sz") or 0)
        except (TypeError, ValueError):
            continue
        after = st0 + (sz if f.get("side") == "B" else -sz)
        eps = 1e-9 + 1e-6 * abs(st0)
        try:
            fpnl = float(f.get("closedPnl") or 0) - float(f.get("fee") or 0)
        except (TypeError, ValueError):
            fpnl = 0.0
        if abs(st0) <= eps:
            opened[coin], eppnl[coin] = t, 0.0
        if coin in eppnl:
            eppnl[coin] += fpnl                         # v77.2: سود/زیان کل پوزیشن (از باز شدن تا بسته شدن) منهای کارمزد
        if abs(st0) > eps and (abs(after) <= eps or st0 * after < 0):
            t0 = opened.pop(coin, None)
            pp_ = eppnl.pop(coin, None)
            if t0 is not None and t >= t0:
                holds.append(t - t0)
                if pp_ is not None:
                    eps_.append((t - t0, pp_))
            if st0 * after < 0:
                opened[coin], eppnl[coin] = t, 0.0
    hold_med = sorted(holds)[len(holds) // 2] / 60000.0 if holds else None
    pw_ = [e for e in eps_ if e[1] > 0]
    pl_ = [e for e in eps_ if e[1] < 0]
    loss_x = loss_gp = hold_x = None
    if len(pl_) >= 3:
        lv = [-e[1] for e in pl_]
        loss_x = max(lv) / (sum(lv) / len(lv))
        if pw_:
            loss_gp = max(lv) / sum(e[1] for e in pw_)
    if len(pw_) >= 3 and len(pl_) >= 3:
        mw = sorted(e[0] for e in pw_)[len(pw_) // 2]
        ml = sorted(e[0] for e in pl_)[len(pl_) // 2]
        hold_x = ml / mw if mw > 0 else None
    if fl:
        first_t, last_t = int(fl[0]["time"]), int(fl[-1]["time"])
        end = last_t if trunc else time.time() * 1000
        span = max((end - first_t) / DAY_MS, 1.0)
    else:
        span = 1.0
    return dict(n=len(orders), closed=len(res),
                wr=len(wins) / len(res) if res else 0, wilson=wilson_lb(len(wins), len(res)),
                pf=(gp / gl if gl > 0 else (99.0 if gp > 0 else 0)),
                conc=(max(wins) / gp if gp > 0 else 1.0),
                cap=trunc, rate=len(orders) / span, active_days=len(days), dd_usd=dd,
                vol=vol, pv=(cum / vol if vol > 0 else 0.0), ent=ent, hold_med=hold_med, hold_n=len(holds),
                pos_n=len(eps_), loss_x=loss_x, loss_gp=loss_gp, hold_x=hold_x)


def count_alltime(addr):
    """تعداد سفارش‌های جدا در ۱۰۰۰۰ fill اخیر + زمان اولین fill. (n, first_ms, capped)
    اگر capped=True، first اولین معامله‌ی واقعی نیست."""
    oids, start, first = set(), 0, None
    for _ in range(ALLTIME_CAP // 2000):
        fl = info({"type": "userFillsByTime", "user": addr, "startTime": int(start)})
        if not fl:
            break
        if first is None:
            first = int(fl[0]["time"])
        for f in fl:
            oids.add(_order_key(f))
        if len(fl) < 2000:
            return len(oids), first, False
        start = int(fl[-1]["time"]) + 1
    return len(oids), first, True


def _hist(w, key, name):
    x = w.get(name) or {}
    out = []
    for p in x.get(key) or []:
        try:
            out.append((float(p[0]), float(p[1])))
        except (TypeError, ValueError, IndexError):
            continue
    out.sort()
    return out


def _interp(h, ts, t):
    """درون‌یابی خطی روی سری مرتب h با آرایه‌ی زمان‌های ts؛ بیرون از بازه به نقطه‌ی انتهایی می‌چسبد"""
    if not h:
        return 0.0
    if t <= ts[0]:
        return h[0][1]
    if t >= ts[-1]:
        return h[-1][1]
    i = bisect_right(ts, t)
    (t0, v0), (t1, v1) = h[i - 1], h[i]
    return v0 + ((t - t0) / (t1 - t0) if t1 > t0 else 0.0) * (v1 - v0)


def _merged(w, key, perp, shift, scale):
    """تاریخچه‌ی ریزتر: سری کل‌دوران (درشت) + جایگزینی بخش اخیر با سری ماه/هفته/روز (ریزتر).
    سودِ پنجره‌های کوتاه ممکن است از صفر شروع شود یا مطلق باشد؛ با هم‌ترازی در نقطه‌ی «الان» هر دو حالت درست می‌شود
    (shift=True برای pnl؛ accountValue مطلق است). اگر پنجره‌ی ریز با سری درشت نخواند، نادیده گرفته می‌شود."""
    nm = (lambda x: "perp" + x) if perp else (lambda x: x[0].lower() + x[1:])
    base = _hist(w, key, nm("AllTime"))
    if len(base) < 2:
        return base
    bts = [p[0] for p in base]
    out = base
    for fine_name in ("Month", "Week", "Day"):
        fine = _hist(w, key, nm(fine_name))
        if len(fine) < 2 or fine[0][0] <= out[0][0]:
            continue
        off = (base[-1][1] - fine[-1][1]) if shift else 0.0
        if shift and abs(fine[0][1] + off - _interp(base, bts, fine[0][0])) > 0.5 * max(scale, 1.0):
            continue
        cut = fine[0][0]
        out = [p for p in out if p[0] < cut] + [(t, v + off) for t, v in fine]
    return out


def pnl_window(addr, days, short_days=0):
    """سود، بازده و ریسک days روز گذشته از تاریخچه‌ی portfolio (شامل سود باز و funding).
    • بازده = TWR (time-weighted): هر زیربازه با ارزش حساب «ابتدای همان زیربازه» سنجیده و زنجیره می‌شود، پس واریز/برداشت
      نه بازده را باد می‌کند نه کوچک. roi_avg (سود÷میانگین حساب، روش قدیمی) فقط برای مقایسه نگه داشته می‌شود؛ flow_pct = واریز منهای برداشت÷میانگین حساب.
    • افت = بیشینه‌ی (افت شاخص TWR، افت سود تجمیعی÷میانگین حساب)؛ cur_dd = افت فعلی از قله‌ی شاخص.
    • تاریخچه‌ی ماه/هفته/روز با کل‌دوران ترکیب می‌شود تا افت‌های کوتاه گم نشوند.
    dict یا None."""
    d = info({"type": "portfolio", "user": addr})
    w = {k: v for k, v in d}
    perp = len((w.get("perpAllTime") or {}).get("pnlHistory") or []) >= 2
    if not perp and len((w.get("allTime") or {}).get("pnlHistory") or []) < 2:
        return None
    raw_av = _hist(w, "accountValueHistory", "perpAllTime" if perp else "allTime")
    scale = (sum(abs(v) for _, v in raw_av) / len(raw_av)) if raw_av else 1.0
    ph = _merged(w, "pnlHistory", perp, True, scale)
    # v61: مخرج (ارزش حساب) از سری allTime (پرپ+اسپات) گرفته می‌شود؛ سری perp فقط مارجین پرپ است و برای ۸۰٪ تریدرها خیلی کوچک
    # (تشخیص diag_av: ۲۴ از ۳۰) و افت/ROI را چندبرابر باد می‌کرد. اگر allTime موجود نبود، به perp برمی‌گردد.
    ah_all = _merged(w, "accountValueHistory", False, False, scale)
    ah = ah_all if (len(ah_all) >= 2 and ah_all[-1][1] > 0) else _merged(w, "accountValueHistory", perp, False, scale)
    if len(ph) < 2 or not ah:
        return None
    ts_p, ts_a = [p[0] for p in ph], [p[0] for p in ah]

    def P(t):
        return _interp(ph, ts_p, t)

    def A(t):
        return _interp(ah, ts_a, t)
    now_ms = time.time() * 1000
    t0 = max(now_ms - days * DAY_MS, ph[0][0])
    pts = [t0] + [t for t in ts_p if t > t0]
    avs = [a for a in (A(t) for t in pts) if a > 0]
    avg_av = sum(avs) / len(avs) if avs else 0.0
    now_pnl = ph[-1][1]
    pnl = now_pnl - P(t0)
    roi_avg = pnl / avg_av if avg_av > 0 else 0.0
    idx = peak_i = 1.0
    mdd_twr = mdd_p = 0.0
    bad = False
    floor_av = 0.1 * avg_av                                 # AV خیلی کوچک (بعد از برداشت بزرگ) بازده را منفجر نکند
    pk = P(pts[0])
    pk_av = max(A(pts[0]), floor_av)                        # v59: ارزش حساب در لحظه‌ی قله
    mdd_e, eq_ref = 0.0, max(avg_av, 1.0)
    for a, b in zip(pts, pts[1:]):
        base_av = max(A(a), floor_av)
        if base_av > 0:
            step = 1 + (P(b) - P(a)) / base_av
            if step < 0.05:
                bad = True                                  # زیان بازه از کل حسابِ ابتدای آن بیشتر شد = ناهماهنگی واریز/برداشت و سود
            idx *= max(step, 0.01)
        peak_i = max(peak_i, idx)
        mdd_twr = max(mdd_twr, 1 - idx / peak_i)
        if P(b) > pk:
            pk, pk_av = P(b), max(A(b), floor_av)
        mdd_p = max(mdd_p, pk - P(b))
        if avg_av > 0 and pk - P(b) > 0:                    # v59: افت = «چند درصدِ حسابِ لحظه‌ی قله» (تعریف استاندارد)، نه ÷ میانگین ۹۰ روز
            d_ = (pk - P(b)) / pk_av
            if d_ > mdd_e:
                mdd_e, eq_ref = d_, pk_av
    twr = idx - 1
    cur_dd_ = 1 - idx / peak_i
    twr_ok = (not bad) and (pnl <= 0 or twr >= 0) and twr <= TWR_SANE
    if not twr_ok and avg_av > 0:                           # v58: TWR قابل‌اتکا نیست؛ روش ساده و افت دلاری
        twr = roi_avg * (ROI_HAIRCUT if pnl > 0 else 1.0)
        mdd_twr = 0.0
        cur_dd_ = (pk - P(pts[-1])) / avg_av
    gaps = [b - a for a, b in zip(pts, pts[1:])]
    netflow = (ah[-1][1] - A(t0)) - pnl                     # تغییر حساب که از سود توضیح داده نمی‌شود ≈ واریز منهای برداشت
    ser = {}
    g = int(now_ms // DAY_MS)
    if avg_av > 0:
        for k in range(int(days)):
            ta, tb = (g - k) * DAY_MS, (g - k + 1) * DAY_MS
            if ta < ph[0][0]:
                break
            ser[g - k] = (P(min(tb, now_ms)) - P(ta)) / avg_av
    return dict(pnl=pnl, roi=twr if avg_av > 0 else 0.0, roi_avg=roi_avg, twr=twr,
                first=int(ph[0][0]), mdd_twr=mdd_twr, mdd_usd=mdd_e, eq_ref=eq_ref,
                mdd=max(mdd_twr, mdd_e), cur_dd=cur_dd_, twr_ok=twr_ok,
                pnl_s=(now_pnl - P(now_ms - short_days * DAY_MS)) if short_days else 0.0,
                pnl_w=now_pnl - P(now_ms - 7 * DAY_MS), smooth=_smooth(ser),
                coarse=(not gaps) or sorted(gaps)[len(gaps) // 2] > DAY_MS or max(gaps) > 3 * DAY_MS or len(pts) < 24,
                netflow=netflow, flow_pct=(netflow / avg_av if avg_av > 0 else 0.0), avg_av=avg_av, ser=ser)


def _smooth(ser, min_days=20):
    """R² رگرسیون خطی منحنی سود تجمعی روی زمان؛ ۰ اگر شیب منفی/صفر است، None اگر کمتر از min_days داده دارد.
    ۱ = صعود کاملاً یکنواخت؛ نزدیک ۰ = پرش‌های ناگهانی/اسپایک."""
    if not ser or len(ser) < min_days:
        return None
    ys, acc = [], 0.0
    for k in sorted(ser):
        acc += ser[k]
        ys.append(acc)
    n = len(ys)
    xs = list(range(n))
    mx, my = (n - 1) / 2, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx <= 0 or syy <= 1e-12:
        return None
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    if sxy <= 0:
        return 0.0
    return (sxy * sxy) / (sxx * syy)


def _corr(a, b):
    """همبستگی پیرسون سود روزانه‌ی دو تریدر (فقط روزهایی که حداقل یکی فعال بوده)؛ None اگر داده کم است"""
    if not a or not b:
        return None
    ks = [k for k in a if k in b and (abs(a[k]) > 1e-9 or abs(b[k]) > 1e-9)]
    if len(ks) < CORR_MIN_DAYS:
        return None
    xs, ys = [a[k] for k in ks], [b[k] for k in ks]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx, syy = sum((x - mx) ** 2 for x in xs), sum((y - my) ** 2 for y in ys)
    if sxx <= 0 or syy <= 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / math.sqrt(sxx * syy)


def verify_age(c):
    """سابقه‌ی واقعی از اولین fill (نه اولین نقطه‌ی portfolio که ممکن است واریز بی‌معامله باشد).
    فقط وقتی همه‌ی fillها در یک صفحه بیایند معتبر است (وگرنه اولین fillِ در دسترس واقعی نیست). False = خیلی جوان."""
    ft = c.get("first_trade")
    if not ft:
        try:
            fl = info({"type": "userFillsByTime", "user": c["addr"], "startTime": 0})
        except Exception as e:                          # v79.2: Fail-closed؛ سابقه تأیید نشد = وارد فهرست نمی‌شود
            print(f"age {short(c['addr'])}: {e!r}", file=sys.stderr)
            c["age_unchecked"] = True
            return False
        if not isinstance(fl, list) or not fl:
            c["age_unchecked"] = True
            return False
        if len(fl) >= 2000:
            return True                                 # بیش از یک صفحه: اولین fill واقعی در دسترس نیست؛ سابقه‌ی portfolio می‌ماند (طراحی v28)
        ft = min(int(f.get("time") or 0) for f in fl)
        c["first_trade"] = ft
    c["first"] = max(c["first"], ft)
    c["hist_days"] = (time.time() * 1000 - c["first"]) / DAY_MS
    return MIN_HISTORY_DAYS <= 0 or c["hist_days"] >= MIN_HISTORY_DAYS


def _pos_sim(a, b):
    """شباهت ورودهای لحظه‌ای دو تریدر: (هم‌سمت، مخالف) = نسبت ورودهای کم‌ورودتر که در POS_CORR_WIN با ورودِ دیگری
    روی همان ارز (هم‌سمت یا سمت مخالف) هم‌زمان بوده. None اگر داده کم است (کمتر از POS_CORR_MIN_ENT ورود)."""
    if not a or not b:
        return None
    na, nb = sum(len(v) for v in a.values()), sum(len(v) for v in b.values())
    if min(na, nb) < POS_CORR_MIN_ENT:
        return None
    small, big = (a, b) if na <= nb else (b, a)
    same = opp = 0
    for (coin, sd), ts in small.items():
        for tgt, is_same in ((big.get((coin, sd)), True), (big.get((coin, "S" if sd == "L" else "L")), False)):
            if not tgt:
                continue
            tgt = sorted(tgt)
            hit = 0
            for t in ts:
                i = bisect_left(tgt, t - POS_CORR_WIN)
                if i < len(tgt) and tgt[i] <= t + POS_CORR_WIN:
                    hit += 1
            if is_same:
                same += hit
            else:
                opp += hit
    n = min(na, nb)
    return same / n, opp / n


def payoff(wr, pf):
    """v64: نسبت میانگین سود به میانگین ضرر هر معامله، از WR و PF. WR=۰ یا ۱ → None (جای دیگری رد می‌شود)."""
    if wr is None or pf is None or wr <= 0 or wr >= 1:
        return None
    return pf * (1 - wr) / wr


def _fill_fields(c, a):
    """نتیجه‌ی تحلیل fills را روی نامزد می‌نویسد (برای قبول‌شده‌ها و ردشده‌های نرم)."""
    c["mdd_f"] = a["dd_usd"] / max(c.get("eq_ref") or c.get("avg_av") or 0, 1.0) if c.get("avg_av", 0) > 0 else 0.0     # v59: ÷ حساب لحظه‌ی قلهٔ بدترین افت
    c["mdd"] = max(c["mdd"], c["mdd_f"])                # افت مؤثر = بدترینِ سه برآورد
    c["fills_status"] = "PARTIAL" if a["cap"] else "COMPLETE"      # v79.3: PARTIAL حتی با REJECT_PARTIAL=0 هرگز مجوز معامله نمی‌گیرد
    c.update(trades=a["n"], closed=a["closed"], wr=a["wr"], wilson=a["wilson"], pf=a["pf"], conc=a["conc"],
             tcap=a["cap"], rate=a["rate"], act=a["active_days"], pv=a["pv"], _ent=a["ent"],
             hold_med=a.get("hold_med"), hold_n=a.get("hold_n", 0),
             pos_n=a.get("pos_n", 0), loss_x=a.get("loss_x"), loss_gp=a.get("loss_gp"), hold_x=a.get("hold_x"))


def ser_stats(ser):
    """از بازده‌ی روزانه‌ی نرمال‌شده (ser): (sharpe سالانه, پایداری ۰..۱) یا (None, None).
    پایداری = ۰٫۶×سهم هفته‌های سودده + ۰٫۴×سهم روزهای سودده (فقط روزهای فعال)."""
    if not ser or len(ser) < 14:
        return None, None
    ks = sorted(ser)
    v = [ser[k] for k in ks]
    n = len(v)
    mean = sum(v) / n
    sd = (sum((x - mean) ** 2 for x in v) / (n - 1)) ** 0.5
    sharpe = mean / sd * (365 ** 0.5) if sd > 1e-12 else None
    wk = {}
    for k in ks:
        wk[k // 7] = wk.get(k // 7, 0.0) + ser[k]
    wpos = sum(1 for x in wk.values() if x > 0) / len(wk)
    act = [x for x in v if abs(x) > 1e-12]
    dpos = sum(1 for x in act if x > 0) / len(act) if act else 0.0
    return sharpe, 0.6 * wpos + 0.4 * dpos


def ft_edge_refresh(st):
    """نتیجه‌ی فوروارد-تست هر تریدر را برای بازسازی بعدی آماده می‌کند (فقط خواندن؛ تریدر بی‌سابقه تعدیل نمی‌گیرد)."""
    FT_EDGE.clear()
    DELAY.clear()
    try:
        for a, z in ((st.get("ft") or {}).get("dl") or {}).items():
            if z and z[0] > 0:
                DELAY[a] = list(z)
        for a, v in ((st.get("ft") or {}).get("tr") or {}).items():
            if v and v[0] > 0:
                FT_EDGE[a] = (int(v[0]), v[2] / v[0])
    except Exception as e:
        print("ft_edge:", repr(e), file=sys.stderr)


def ft_factor(addr):
    """ضریب امتیاز از فوروارد-تست: ۱ ± FT_ADJ؛ نمونه‌ی ناکافی = ۱ (بدون جریمه)."""
    e = FT_EDGE.get(addr)
    if not e or FT_ADJ <= 0 or e[0] < FT_MIN_N or FT_EDGE_SCALE <= 0:
        return 1.0, None
    n, m = e
    x = max(-1.0, min(1.0, m / FT_EDGE_SCALE)) * min(1.0, n / (2.0 * FT_MIN_N))
    return 1.0 + FT_ADJ * x, (n, m)


def cheap_order(items):
    """ترتیب ورود به مرحله‌ی ۲ (fills) فقط از اطلاعات portfolio: ROI، بازده÷افت، Sharpe، پایداری، تکانه‌ی ۳۰ روزه؛
    ضرر ۷ روزه ۱۰٪ جریمه. سود دلاری خام وزن ندارد (فقط شکستن تساوی)."""
    if CHEAP_SORT == "pnl" or len(items) < 2:
        return sorted(items, key=lambda x: -x["pnl"])
    for c in items:
        sh, cn = ser_stats(c.get("_ser"))
        c["_cs"] = (c["roi"], c["roi"] / max(c["mdd"], DD_FLOOR), sh if sh is not None else -99.0,
                    cn if cn is not None else 0.0, c.get("pnl_s", 0.0) / c["avg_av"] if c.get("avg_av", 0) > 0 else 0.0)
    ranks = []
    for j in range(5):
        srt = sorted(c["_cs"][j] for c in items)
        m = max(len(srt) - 1, 1)
        ranks.append({id(c): (bisect_left(srt, c["_cs"][j]) + bisect_right(srt, c["_cs"][j]) - 1) / 2 / m for c in items})
    w = (0.15, 0.25, 0.20, 0.20, 0.10)
    tw = sum(w)                                         # v55: نرمال‌سازی؛ جمع وزن‌ها دقیقاً ۱ (سود دلاری خام وزنی ندارد، فقط شکستن تساوی)
    for c in items:
        sc = sum(w[j] * ranks[j][id(c)] for j in range(5)) / tw
        c["_cq"] = sc * (0.9 if c.get("pnl_w", 0.0) < 0 else 1.0)
    out = sorted(items, key=lambda x: (-x["_cq"], -x["pnl"]))
    for c in items:
        c.pop("_cs", None)
        c.pop("_cq", None)
    return out


HIST_CFG_KEYS = ("MIN_ACCOUNT", "MIN_ROI", "MIN_PNL", "MIN_ALLTIME_PNL", "MIN_AVG_AV", "MIN_HISTORY_DAYS", "MAX_DD", "MAX_CUR_DD", "MAX_ROI",
                 "MIN_SMOOTH", "MIN_SHARPE", "MAX_VALID_DD", "SHARPE_CAP", "MAX_LOSS_X", "MAX_LOSS_GP", "MAX_HOLD_X", "MAX_UNREAL_DD", "MIN_LIVE_AV", "REJECT_PARTIAL", "MIN_CONS", "MIN_TRADES", "MAX_ORD_DAY", "MIN_PNL_VOL", "MIN_PAYOFF", "MIN_WINRATE", "MIN_PF",
                 "MAX_CONC", "MAX_WR", "MAX_PF", "CORR_MAX", "POS_CORR_MAX", "MIN_TOP", "TOP_N", "RANK_DAYS")


def holdloss_bad(a):
    """v79.2: فیلتر ضرر پوزیشن (واحد، مشترک بین مسیر عادی و Backfill). برمی‌گرداند 'holdloss' یا 'holdloss_partial' یا None.
    fills ناقص (cap) و فیلتر ضرر روشن = شاخص قطعی نیست (بخش جدیدتر دانلود نشده) ⇒ رد."""
    on = MAX_LOSS_X > 0 or MAX_LOSS_GP > 0 or MAX_HOLD_X > 0
    if on and REJECT_PARTIAL and a.get("cap"):
        return "holdloss_partial"
    if ((MAX_LOSS_X > 0 and a.get("loss_x") is not None and a["loss_x"] > MAX_LOSS_X)
            or (MAX_LOSS_GP > 0 and a.get("loss_gp") is not None and a["loss_gp"] > MAX_LOSS_GP)
            or (MAX_HOLD_X > 0 and a.get("hold_x") is not None and a["hold_x"] > MAX_HOLD_X)):
        return "holdloss"
    return None


def hard_reason(c, a):
    """v79.2: شرط‌های «هرگز شل نمی‌شود» در یک تابع؛ هم مسیر عادی مرحله‌ی ۲ و هم Backfill از همین استفاده می‌کنند."""
    if MAX_VALID_DD > 0 and c["mdd"] > MAX_VALID_DD:
        return "invalid_dd"
    if (MAX_WR > 0 and a["wr"] > MAX_WR) or (MAX_PF > 0 and a["pf"] > MAX_PF):
        return "unrealistic"
    if MAX_ORD_DAY > 0 and a["rate"] > MAX_ORD_DAY:
        return "scalper"
    po = payoff(a["wr"], a["pf"])
    if MIN_PAYOFF > 0 and (po is None or po < MIN_PAYOFF):
        return "payoff"
    return holdloss_bad(a)


def select_traders(exclude=()):
    """دو مرحله + انتخاب متنوع:
    ۱) استخر لیدربرد → portfolio (ارزان) → فیلتر سود/ROI(TWR)/سابقه/افت/افت فعلی/سازگاری
    ۲) STAGE2_SIZE نفر پرسودتر → fills چندصفحه‌ای (گران) → فیلتر نمونه/فعالیت/اسکالپ/کیفیت/افت realized
    ۳) امتیاز (سود، ROI، ROI÷افت، کیفیت؛ تعداد فقط ضریب اطمینان) → حذف کپی/هج (همبستگی) → تأیید سن از اولین fill"""
    REBUILD["rid"] = f"{time.time_ns()}"                 # v79.3: شناسه‌ی این بازسازی؛ ثبت تکراری در تاریخچه را می‌گیرد
    rows = get_json(LB_URL).get("leaderboardRows", [])
    cands = []
    for r in rows:
        try:
            w = {k: v for k, v in r.get("windowPerformances", [])}
            mon, allt, wk = w.get("month"), w.get("allTime"), w.get("week") or {}
            if not mon or not allt:
                continue
            av = float(r.get("accountValue") or 0)
            apnl, mpnl, vlm = float(allt["pnl"]), float(mon["pnl"]), float(mon["vlm"])
            if av < MIN_ACCOUNT or apnl < MIN_ALLTIME_PNL or vlm / av > MAX_TURNOVER or mpnl <= 0:   # v57: سود ماه ≤ ۰ حتماً در مرحله‌ی ۱ رد می‌شد؛ API هدر نرود
                continue
            cands.append(dict(addr=r["ethAddress"].lower(), name=r.get("displayName") or "",
                              av=av, alltime=apnl, mpnl=mpnl, wpnl=float(wk.get("pnl") or 0),
                              mroi=float(mon.get("roi") or 0), aroi=apnl / av, turnover=vlm / av))
        except Exception:
            continue
    cands = [c for c in cands if c["addr"] not in exclude]      # /ban
    k = max(POOL_SIZE // 5, 1)                        # پنج منبع تا تریدر خوبِ خارج از «برترین‌های ماه/کل» هم دیده شود
    pool = {}
    for key in ("mpnl", "wpnl", "alltime", "mroi", "aroi"):
        src = cands
        if key == "mroi" and MAX_LB_ROI > 0:           # v57: ROI چندهزار درصدی معمولاً شانس/اهرم دیوانه است
            src = [c for c in cands if c["mroi"] <= MAX_LB_ROI]
        elif key == "aroi":                            # v57: بازده بلندمدت روی حساب فعلی، فقط وقتی هفته هم سودده است
            src = [c for c in cands if c["wpnl"] > 0]
        for c in sorted(src, key=lambda x: -x[key])[:k]:
            pool[c["addr"]] = c
    cands = list(pool.values())
    since_ms = int((time.time() - RANK_DAYS * 86400) * 1000)
    now_ms = time.time() * 1000
    weak = young = few = thin = scalp = lowpv = dd = curdd = incons = q = 0
    wkneg = roihi = choppy = lowsh = lowcons = 0
    smallav = bag = lowpay = liveav = livebad = 0
    mdds, rej2 = [], []                               # v60: فقط تشخیصی (توزیع افت مرحله‌ی ۱؛ دلیل ردشدن مرحله‌ی ۲)
    disp_n = 0
    w_roi_twr = dd_twr = dd_usd = 0                   # تشخیصی: ردشدن فقط به‌خاطر TWR / فقط به‌خاطر افت دلاری (فیلترها عوض نمی‌شوند)
    w_loss = w_roi = w_pnl = 0                        # تفکیک «ضعیف/منفی»: ضرر ۹۰ روزه / ROI کم / سود دلاری کم
    err1 = err2 = 0                                   # خطای API در مرحله‌ی ۱ و ۲ (قبلاً بی‌صدا نادیده گرفته می‌شد)
    s1, soft1, soft2 = [], [], []                     # soft1/soft2: ردشده‌های «نرم» برای تکمیل تا MIN_TOP
    audit = {}                                        # v77: سرنوشت هر حسابِ استخر در این بازسازی (برای history.py)
    for i, c in enumerate(cands, 1):                  # مرحله‌ی ۱: فقط portfolio
        try:
            res = pnl_window(c["addr"], RANK_DAYS, CONSIST_DAYS)
        except Exception as e:
            print(f"portfolio {short(c['addr'])}: {e!r}", file=sys.stderr)
            err1 += 1
            audit[c["addr"]] = ("E", "api1")
            continue
        disputed = bool(ROI_CROSSCHECK and res and res["pnl"] > 0 and res["roi"] < MIN_ROI and res.get("roi_avg", 0) >= MIN_ROI
                        and res["pnl"] >= MIN_PNL and res.get("pnl_s", 0) > 0)
        if (not res or res["pnl"] <= 0 or res["roi"] < MIN_ROI or res["pnl"] < MIN_PNL) and not disputed:
            weak += 1
            audit[c["addr"]] = ("R1", "weak")
            if not res or res["pnl"] <= 0:
                w_loss += 1
            elif res["roi"] < MIN_ROI:
                w_roi += 1
                if res.get("roi_avg", 0) >= MIN_ROI and res["pnl"] >= MIN_PNL:
                    w_roi_twr += 1                          # TWR می‌گوید ضعیف ولی ROI ساده (سود÷میانگین حساب) قبول است
            else:
                w_pnl += 1
        else:
            c.update(pnl=res["pnl"], roi=res["roi"], roi_avg=res["roi_avg"], first=res["first"], mdd=res["mdd"],
                     pnl_s=res["pnl_s"], cur_dd=res["cur_dd"], coarse=res["coarse"], flow_pct=res["flow_pct"],
                     avg_av=res["avg_av"], _ser=res["ser"], pnl_w=res.get("pnl_w", 0.0), smooth=res.get("smooth"),
                     mdd_twr=res.get("mdd_twr"), mdd_usd=res.get("mdd_usd"), eq_ref=res.get("eq_ref"))
            if disputed:
                disp_n += 1
                c["roi_disputed"], c["roi_twr"], c["roi"] = True, res["roi"], res["roi_avg"] * ROI_HAIRCUT
            c["hist_days"] = (now_ms - c["first"]) / DAY_MS
            mdds.append(c["mdd"])
            if MIN_AVG_AV > 0 and c["avg_av"] < MIN_AVG_AV:
                smallav += 1                                # v57: بدون شل‌شدن
                audit[c["addr"]] = ("R1", "smallav")
            elif MIN_HISTORY_DAYS > 0 and c["hist_days"] < MIN_HISTORY_DAYS:
                young += 1
                audit[c["addr"]] = ("R1", "young")
                if c["hist_days"] >= RELAX_MIN_DAYS and c["mdd"] <= RELAX_MAX_DD and c["cur_dd"] <= RELAX_CUR_DD and c["pnl_s"] > 0:
                    soft1.append((2, "سابقه‌ی کم", c))
            elif MAX_DD > 0 and c["mdd"] > MAX_DD:
                dd += 1
                audit[c["addr"]] = ("R1", "dd")
                if c.get("mdd_usd") is not None:
                    if c["mdd_usd"] <= MAX_DD < c["mdd_twr"]:
                        dd_twr += 1                         # فقط افتِ شاخص TWR از سقف رد شده
                    elif c["mdd_twr"] <= MAX_DD < c["mdd_usd"]:
                        dd_usd += 1                         # فقط افت دلاری÷میانگین حساب رد شده
                if c["mdd"] <= RELAX_MAX_DD and c["cur_dd"] <= RELAX_CUR_DD and c["pnl_s"] > 0:
                    soft1.append((2, "افت زیاد", c))
            elif MAX_CUR_DD > 0 and c["cur_dd"] > MAX_CUR_DD:
                curdd += 1
                audit[c["addr"]] = ("R1", "curdd")
                if c["cur_dd"] <= RELAX_CUR_DD and c["pnl_s"] > 0:
                    soft1.append((2, "افت فعلی", c))
            elif CONSIST_DAYS > 0 and c["pnl_s"] <= 0:
                incons += 1
                audit[c["addr"]] = ("R1", "incons")
            elif WEEK_GREEN and c["pnl_w"] < 0:
                wkneg += 1
                audit[c["addr"]] = ("R1", "wkneg")
            elif MAX_ROI > 0 and c["roi"] > MAX_ROI:
                roihi += 1
                audit[c["addr"]] = ("R1", "roihi")
            elif MIN_SMOOTH > 0 and c["smooth"] is not None and c["smooth"] < MIN_SMOOTH:
                choppy += 1
                audit[c["addr"]] = ("R1", "choppy")
                if c["smooth"] >= RELAX_SMOOTH_FRAC * MIN_SMOOTH:
                    soft1.append((2, "منحنی نامنظم", c))
            elif MIN_SHARPE > 0 and not ((lambda v: v is not None and v >= MIN_SHARPE)(ser_stats(c["_ser"])[0])):
                lowsh += 1
                audit[c["addr"]] = ("R1", "lowsh")
                v_ = ser_stats(c["_ser"])[0]
                if v_ is not None and v_ >= RELAX_QS_FRAC * MIN_SHARPE and c["mdd"] <= RELAX_MAX_DD and c["pnl_s"] > 0:
                    soft1.append((2, "Sharpe کم", c))
            elif MIN_CONS > 0 and not ((lambda v: v is not None and v >= MIN_CONS)(ser_stats(c["_ser"])[1])):
                lowcons += 1
                audit[c["addr"]] = ("R1", "lowcons")
                v_ = ser_stats(c["_ser"])[1]
                if v_ is not None and v_ >= RELAX_QS_FRAC * MIN_CONS and c["mdd"] <= RELAX_MAX_DD and c["pnl_s"] > 0:
                    soft1.append((2, "پایداری کم", c))
            else:
                s1.append(c)
                audit[c["addr"]] = ("C", "cut")   # تا مرحله‌ی ۲ نرسد = رأی ندارد
        if i % 50 == 0:
            print(f"stage1 {i}/{len(cands)} ({len(s1)} ok)", flush=True)
    s1 = cheap_order(s1)                               # v54: برش مرحله‌ی ۲ با امتیاز ارزان کیفیت‌محور (CHEAP_SORT=pnl = قدیمی)
    good = []
    for i, c in enumerate(s1[:STAGE2_SIZE], 1):       # مرحله‌ی ۲: fills
        try:
            a = analyze_fills(c["addr"], since_ms)
        except Exception as e:
            print(f"fills {short(c['addr'])}: {e!r}", file=sys.stderr)
            err2 += 1
            audit[c["addr"]] = ("E", "api2")
            continue
        _fill_fields(c, a)
        if MAX_VALID_DD > 0 and c["mdd"] > MAX_VALID_DD:            # v77.1: INVALID_DD؛ هرگز وارد رتبه‌بندی/شل‌شدن نمی‌شود
            rej2.append(("invalid_dd", c["addr"], a["n"], a["wr"], a["pf"], a["rate"], c["mdd"], a["conc"], a["pv"]))
            continue
        unreal = (MAX_WR > 0 and a["wr"] > MAX_WR) or (MAX_PF > 0 and a["pf"] > MAX_PF)   # v57
        soft_ok = a["pf"] >= 1.0 and not unreal and not (MAX_ORD_DAY > 0 and a["rate"] > MAX_ORD_DAY) and c["mdd"] <= RELAX_MAX_DD
        if unreal and a["closed"] >= 10:
            bag += 1                                    # آمار بسته‌شده‌ها واقعی به نظر نمی‌رسد؛ هرگز شل نمی‌شود
            rej2.append(("unrealistic", c["addr"], a["n"], a["wr"], a["pf"], a["rate"], c["mdd"], a["conc"], a["pv"]))
            continue
        if a["n"] < MIN_TRADES:
            few += 1
            rej2.append(("few", c["addr"], a["n"], a["wr"], a["pf"], a["rate"], c["mdd"], a["conc"], a["pv"]))
            if soft_ok and a["n"] >= max(MIN_TRADES // 2, 10):
                soft2.append((1, "کم‌سفارش", c))
            continue
        if MAX_ORD_DAY > 0 and a["rate"] > MAX_ORD_DAY:
            scalp += 1
            rej2.append(("scalper", c["addr"], a["n"], a["wr"], a["pf"], a["rate"], c["mdd"], a["conc"], a["pv"]))
            continue
        if MIN_PNL_VOL > 0 and a["pv"] < MIN_PNL_VOL:
            rej2.append(("lowpv", c["addr"], a["n"], a["wr"], a["pf"], a["rate"], c["mdd"], a["conc"], a["pv"]))
            lowpv += 1                                  # پرگردش/کم‌ارزش: سود کم به‌ازای هر دلار حجم
            if soft_ok:
                soft2.append((1, "سود به حجم کم", c))
            continue
        if a["closed"] < MIN_CLOSED or (not a["cap"] and a["active_days"] < MIN_ACTIVE_DAYS):
            rej2.append(("thin", c["addr"], a["n"], a["wr"], a["pf"], a["rate"], c["mdd"], a["conc"], a["pv"]))
            thin += 1                                   # روزهای فعال فقط وقتی سنجیده می‌شود که کل بازه خوانده شده باشد
            if soft_ok:
                soft2.append((1, "نمونه‌ی کم", c))
            continue
        po = payoff(a["wr"], a["pf"])
        if MIN_PAYOFF > 0 and po is not None and po < MIN_PAYOFF:      # v64: هرگز شل نمی‌شود
            lowpay += 1
            rej2.append(("payoff", c["addr"], a["n"], a["wr"], a["pf"], a["rate"], c["mdd"], a["conc"], a["pv"]))
            continue
        if a["wr"] < MIN_WINRATE or a["pf"] < MIN_PF or (MAX_CONC > 0 and a["conc"] > MAX_CONC):
            q += 1
            rej2.append(("quality", c["addr"], a["n"], a["wr"], a["pf"], a["rate"], c["mdd"], a["conc"], a["pv"]))
            if soft_ok:
                soft2.append((1, "کیفیت معاملات", c))
            continue
        bag_ = holdloss_bad(a)
        if bag_:                                       # v77.2/v79.2: ضرر بزرگ/نگهداری ضررده یا داده‌ی ناقص؛ هرگز شل نمی‌شود
            rej2.append((bag_, c["addr"], a["n"], a["wr"], a["pf"], a["rate"], c["mdd"], a["conc"], a["pv"]))
            continue
        if MAX_DD > 0 and c["mdd"] > dd_cap(a["wr"]):
            rej2.append(("dd_realized", c["addr"], a["n"], a["wr"], a["pf"], a["rate"], c["mdd"], a["conc"], a["pv"]))
            dd += 1
            if soft_ok:
                soft2.append((3, "افت زیاد", c))
            continue
        bad_ = live_gate(c)                             # v79.1: ارزش زنده + زیان باز، Fail-closed (بررسی نشد = رد)
        if bad_:
            if bad_ == "live_unchecked":
                err2 += 1
            elif bad_ == "live_av":
                liveav += 1
            rej2.append((bad_, c["addr"], a["n"], a["wr"], a["pf"], a["rate"], c["mdd"], a["conc"], a["pv"]))
            continue
        if ALLTIME_TRADES:                             # اختیاری و گران: حداکثر ۱۰۰۰۰ fill اخیر
            try:
                c["all_n"], ft, c["all_cap"] = count_alltime(c["addr"])
                if not c["all_cap"] and ft:
                    c["first_trade"] = ft
            except Exception as e:
                print(f"alltime {short(c['addr'])}: {e!r}", file=sys.stderr)
        good.append(c)
        if i % 25 == 0:
            print(f"stage2 {i}/{min(len(s1), STAGE2_SIZE)} ({len(good)} ok)", flush=True)

    for r_ in rej2:                                    # v77: ردشده‌های مرحله‌ی ۲ (دلیل از rej2)
        audit[r_[1]] = ("R2", r_[0])
    for c in good:
        audit[c["addr"]] = ("P", "")                  # همه‌ی فیلترها را گذرانده

    def pct(key):                                      # رتبه‌ی درصدی (۰ تا ۱)؛ برای مقادیر مساوی میانگین رتبه
        srt = sorted(x[key] for x in good)
        m = max(len(srt) - 1, 1)
        return {id(x): (bisect_left(srt, x[key]) + bisect_right(srt, x[key]) - 1) / 2 / m for x in good}

    for c in good:
        c["dd_s"] = max(c["mdd"], DD_FLOOR)
        c["radj"] = c["roi"] / c["dd_s"]
        c["qpf"] = min(c["pf"], 5.0)
        c["sharpe"], c["cons"] = ser_stats(c.get("_ser"))
        c["sharpe_k"] = (min(c["sharpe"], SHARPE_CAP) if SHARPE_CAP > 0 else c["sharpe"]) if c["sharpe"] is not None else -99.0
        c["cons_k"] = c["cons"] if c["cons"] is not None else 0.0
        c["copy"] = max(0.0, 1.0 - c["rate"] / MAX_ORD_DAY) if MAX_ORD_DAY > 0 and c.get("rate") is not None else 1.0
        if HOLD_COPY_FRAC > 0 and HOLD_GOOD_MIN > 0 and c.get("hold_med") is not None and c.get("hold_n", 0) >= HOLD_MIN_N:
            c["copy"] = (1 - HOLD_COPY_FRAC) * c["copy"] + HOLD_COPY_FRAC * min(1.0, c["hold_med"] / HOLD_GOOD_MIN)
    pp, pr, pk, pw, pq = pct("pnl"), pct("roi"), pct("radj"), pct("wilson"), pct("qpf")
    psh, pcn = pct("sharpe_k"), pct("cons_k")
    ws = [max(W_PNL, 0.0), max(W_ROI, 0.0), max(W_RISK, 0.0), max(W_QUAL, 0.0), max(W_SHARPE, 0.0), max(W_CONS, 0.0), max(W_COPY, 0.0)]
    tot_w = sum(ws) or 1.0
    wp, wr_, wk, wq, wsh, wcn, wcp = (x / tot_w for x in ws)
    for c in good:
        base = (wp * pp[id(c)] + wr_ * pr[id(c)] + wk * pk[id(c)] + wq * (0.5 * pw[id(c)] + 0.5 * pq[id(c)])
                + wsh * psh[id(c)] + wcn * pcn[id(c)] + wcp * c["copy"])
        if RANK_MODE == "winrate":
            base = c["wilson"]                            # درصد موفقیتِ تعدیل‌شده با اندازه‌ی نمونه (نمونه‌ی کوچک خودکار تنبیه می‌شود)
        conf = 0.6 + 0.4 * min(1.0, c["closed"] / CONF_CLOSED) if CONF_CLOSED > 0 else 1.0
        pen = 1 - (RISK_PEN * min(1.0, c["dd_s"] / MAX_DD) if MAX_DD > 0 else 0.0)
        fwd, fe = ft_factor(c["addr"])
        if fe:
            c["fwd_n"], c["fwd_m"] = fe
        if DELAY.get(c["addr"]):
            c["dl"] = DELAY[c["addr"]]                  # فقط نمایش/تحلیل؛ وزنی در امتیاز ندارد
        c["score"] = base * conf * pen * fwd
    good.sort(key=lambda x: (-x["score"], -x["pnl"]))
    top, corr_skip, pos_skip, young2 = [], 0, 0, 0
    corr_def = []
    for c in good:                                     # انتخاب متنوع + تأیید سن؛ تا پر شدن TOP_N
        if len(top) >= TOP_N:
            break
        if CORR_MAX > 0:
            hit = None
            for t in top:
                r = _corr(c.get("_ser"), t.get("_ser"))
                if r is not None and abs(r) >= CORR_MAX:
                    hit = (t, r)
                    break
            if hit:
                corr_skip += 1
                corr_def.append(c)
                continue
        if POS_CORR_MAX > 0:                           # کپی/هج روی ورودهای لحظه‌ای (نه فقط سود روزانه)
            phit = None
            for t in top:
                sm = _pos_sim(c.get("_ent"), t.get("_ent"))
                if sm and max(sm) >= POS_CORR_MAX:
                    phit = (t, sm)
                    break
            if phit:
                pos_skip += 1
                corr_def.append(c)
                print(f"pos-corr skip {short(c['addr'])} vs {short(phit[0]['addr'])}: same={phit[1][0]:.2f} opp={phit[1][1]:.2f}", file=sys.stderr)
                continue
        if AGE_VERIFY and not verify_age(c):
            young2 += 1
            continue
        top.append(c)
    relaxed_n = 0
    want = min(MIN_TOP, TOP_N) if MIN_TOP > 0 else 0
    if len(top) < want:                                # کمبود: شل‌کردن پله‌پله (هرگز: منفی، اسکالپر/HFT، API خراب)
        have = {t["addr"] for t in top}
        pool_b = [x for x in soft2 if x[2]["addr"] not in have
                  and x[2].get("pf", 0) >= RELAX_MIN_PF and x[2].get("pv", 0) >= RELAX_MIN_PV
                  and x[2].get("closed", 0) >= MIN_CLOSED
                  and (x[2].get("cap") or x[2].get("active_days", 0) >= MIN_ACTIVE_DAYS)
                  and holdloss_bad(dict(cap=x[2].get("tcap"), loss_x=x[2].get("loss_x"), loss_gp=x[2].get("loss_gp"), hold_x=x[2].get("hold_x"))) is None   # v79.2: ردشده‌های نرم مرحله‌ی ۲ هم از فیلتر ضرر نمی‌گذرند
                  and (MIN_PAYOFF <= 0 or (payoff(x[2].get("wr"), x[2].get("pf")) is not None
                                           and payoff(x[2].get("wr"), x[2].get("pf")) >= MIN_PAYOFF))]   # v66
        for tier, why, c in sorted(soft1, key=lambda x: -x[2]["pnl"])[:BACKFILL_MAX]:
            if len(pool_b) >= 3 * want:
                break
            try:
                a = analyze_fills(c["addr"], since_ms)
            except Exception as e:
                print(f"fills(backfill) {short(c['addr'])}: {e!r}", file=sys.stderr)
                err2 += 1
                continue
            _fill_fields(c, a)
            if (a["n"] >= max(MIN_TRADES // 2, 10) and a["closed"] >= MIN_CLOSED
                    and (a["cap"] or a["active_days"] >= MIN_ACTIVE_DAYS)
                    and a["pf"] >= 1.0 and c["mdd"] <= RELAX_MAX_DD
                    and hard_reason(c, a) is None             # v79.2: ضرر پوزیشن، payoff، WR/PF غیرواقعی، اسکالپر، INVALID_DD
                    and a["wr"] >= MIN_WINRATE and a["pf"] >= MIN_PF
                    and (MAX_CONC <= 0 or a["conc"] <= MAX_CONC) and (MIN_PNL_VOL <= 0 or a["pv"] >= MIN_PNL_VOL)):
                pool_b.append((tier, why, c))
        pool_b.sort(key=lambda x: (x[0], -(x[2]["roi"] / max(x[2]["mdd"], DD_FLOOR))))
        pool_b += [(4, "همبستگی", c) for c in corr_def if c["addr"] not in have]
        for tier, why, c in pool_b:
            if len(top) >= want:
                break
            if c["addr"] in have:
                continue
            if tier < 4:                                # همبستگی فقط در آخرین پله نادیده گرفته می‌شود
                if CORR_MAX > 0 and any((lambda r: r is not None and abs(r) >= CORR_MAX)(_corr(c.get("_ser"), t.get("_ser"))) for t in top):
                    continue
                if POS_CORR_MAX > 0 and any((lambda sm: sm and max(sm) >= POS_CORR_MAX)(_pos_sim(c.get("_ent"), t.get("_ent"))) for t in top):
                    continue
            if not c.get("live_ok"):                    # v79.1: شل‌شده‌ها هم باید ارزش زنده و زیان باز را بگذرانند (قبلاً این بررسی را دور می‌زدند)
                bad_ = live_gate(c)
                if bad_:
                    if bad_ == "live_unchecked":
                        err2 += 1
                    livebad += 1
                    continue
            if AGE_VERIFY and why != "سابقه‌ی کم" and not verify_age(c):
                young2 += 1
                continue
            c["relaxed"], c["score"] = why, 0.0
            c["sharpe"], c["cons"] = ser_stats(c.get("_ser"))      # v57: فقط نمایش (در امتیاز نیست)
            have.add(c["addr"])
            top.append(c)
            relaxed_n += 1
    for c in corr_def:
        if audit.get(c["addr"], ("",))[0] == "P":
            audit[c["addr"]] = ("P", "corr")           # فیلترها را گذرانده ولی به‌خاطر همبستگی کنار رفته
    for c in top:
        if c.get("relaxed"):
            audit[c["addr"]] = ("X", c["relaxed"])     # شل‌شده
    for c in good + top:
        c.pop("_ser", None)
        c.pop("sharpe_k", None)
        c.pop("cons_k", None)
        c.pop("_ent", None)
    for i, t in enumerate(top, 1):
        t["rank"] = i
        t["insufficient"] = t.get("loss_x") is None or t.get("hold_x") is None     # v79.3: INSUFFICIENT_SAMPLE (کمتر از ۳ ضرر/۳ سود)؛ رد نمی‌شود ولی مجوز معامله ندارد
    print(f"filter: pool {len(cands)}, {weak} weak/negative/small {RANK_DAYS}d, {young} < {MIN_HISTORY_DAYS}d account history, {dd} drawdown > {MAX_DD:.0%}, "
          f"{curdd} current drawdown > {MAX_CUR_DD:.0%}, {incons} negative {CONSIST_DAYS}d, {disp_n} ROI disputed (crosscheck), {wkneg} negative 7d, {roihi} ROI > {MAX_ROI:.0%}, {choppy} choppy curve, {lowsh} low Sharpe, {lowcons} low consistency, {smallav} small avg account (<{MIN_AVG_AV:,.0f}), "
          f"{min(len(s1), STAGE2_SIZE)}/{len(s1)} to stage2, {few} < {MIN_TRADES} orders, {bag} unrealistic WR/PF, {thin} thin sample, {scalp} scalper, {lowpv} low pnl/vol, {q} trade-quality, {lowpay} low payoff, {liveav} live AV < {MIN_LIVE_AV:,.0f}, {livebad} relaxed rejected by live check, "
          f"{len(good)} passed, {corr_skip} correlated, {pos_skip} position-correlated, {young2} young by first fill, {len(top)} selected ({relaxed_n} relaxed to reach MIN_TOP={MIN_TOP}), "
          f"API errors: stage1 {err1}/{len(cands)}, stage2 {err2}/{min(len(s1), STAGE2_SIZE)}", flush=True)
    n2 = min(len(s1), STAGE2_SIZE)
    REBUILD["mdds"], REBUILD["rej2"] = mdds, rej2
    REBUILD["audit"] = audit
    REBUILD["metrics"] = {c["addr"]: {k: c.get(k) for k in ("roi", "mdd", "pf", "wr", "score", "rank")} for c in cands}
    REBUILD["metrics"].update({t["addr"]: {k: t.get(k) for k in ("roi", "mdd", "pf", "wr", "score", "rank")} for t in top})
    REBUILD["cfg"] = {k: globals().get(k) for k in HIST_CFG_KEYS}
    REBUILD["stats"] = dict(err1=err1, n1=len(cands), err2=err2, n2=n2, good=len(good), top=len(top))
    REBUILD["last"] = (f"آخرین بازسازی (استخر {len(cands)}): ROI مورد اختلاف (پذیرفته‌شده با ضریب {ROI_HAIRCUT:g}) {disp_n} · ضعیف/منفی {weak} (ضرر ۹۰ روزه {w_loss} · ROI زیر {MIN_ROI:.0%} {w_roi} (فقط TWR ضعیف می‌گوید، ROI ساده قبول: {w_roi_twr}) · سود دلاری زیر {money(MIN_PNL)} {w_pnl}) · سابقه‌ی کم {young} · افت حداکثر {dd} (فقط افت TWR: {dd_twr} · فقط افت دلاری: {dd_usd}) · افت فعلی {curdd} · ناپایدار {incons} · هفته‌ی منفی {wkneg} · ROI مشکوک {roihi} · منحنی نامنظم {choppy} · "
                       f"حساب کوچک (میانگین) {smallav} · WR/PF غیرواقعی {bag} · کم‌سفارش {few} · نمونه‌ی کم {thin} · اسکلپر {scalp} · سود/حجم کم {lowpv} · کیفیت {q} · نسبت سود به ضرر کم {lowpay} · ارزش زنده‌ی کم {liveav} · شل‌شده‌ی ردشده در بررسی زنده {livebad} → {len(good)} قبول → "
                       f"همبستگی سود {corr_skip} · همبستگی ورود {pos_skip} · جوان {young2} → {len(top)} انتخاب (شل‌شده برای رسیدن به حداقل: {relaxed_n}) · "
                       f"خطای API: مرحله‌ی ۱ {err1}/{len(cands)} · مرحله‌ی ۲ {err2}/{n2}")
    return top, len(rows), len(good)


def recheck_traders(addrs):
    """بررسی سلامت سبک تریدرهای فعلی (فقط portfolio؛ ۲۰ وزن هر نفر). {addr: dict(pnl, roi, mdd, cur_dd, pnl_s, flow_pct)}"""
    out = {}
    for a in addrs:
        try:
            r = pnl_window(a, RANK_DAYS, CONSIST_DAYS)
        except Exception as e:
            print(f"recheck {short(a)}: {e!r}", file=sys.stderr)
            continue
        if r:
            out[a] = {k: r[k] for k in ("pnl", "roi", "mdd", "cur_dd", "pnl_s", "flow_pct", "coarse")}
    return out


def demote_reasons(r, t):
    """دلیل‌های ردشدن در بررسی دوباره. آستانه‌های افت کمی شل‌ترند (هیسترزیس) تا مرزنشین‌ها نوسان نکنند."""
    why = []
    if r["pnl"] <= 0:
        why.append(f"سود {RANK_DAYS} روزه منفی شد ({smoney(r['pnl'])})")
    if CONSIST_DAYS > 0 and r["pnl_s"] <= 0:
        why.append(f"سود {CONSIST_DAYS} روز اخیر منفی ({smoney(r['pnl_s'])})")
    dd = max(r["mdd"], t.get("mdd_f") or 0)
    dd_cap_, cur_cap = (RELAX_MAX_DD, RELAX_CUR_DD) if t.get("relaxed") else (MAX_DD * 1.15, MAX_CUR_DD * 1.2)
    if MAX_DD > 0 and dd > dd_cap_:
        why.append(f"افت {100 * dd:.0f}٪ (سقف {100 * dd_cap_ / (1 if t.get('relaxed') else 1.15):.0f}٪)")
    if MAX_CUR_DD > 0 and r["cur_dd"] > cur_cap:
        why.append(f"افت فعلی از قله {100 * r['cur_dd']:.0f}٪")
    return why


# ------------------------------------------------------------------ positions
def fetch_positions(addr):
    d = info({"type": "clearinghouseState", "user": addr})
    out = {}
    for ap in d.get("assetPositions", []):
        p = ap.get("position", ap)
        szi = float(p["szi"])
        if szi == 0:
            continue
        lev = p.get("leverage") or {}
        out[p["coin"]] = dict(
            szi=szi, entry=float(p.get("entryPx") or 0), value=abs(float(p.get("positionValue") or 0)),
            upnl=float(p.get("unrealizedPnl") or 0), lev=lev.get("value"), lt=lev.get("type"),
            liq=float(p["liquidationPx"]) if p.get("liquidationPx") else None)
    av = float((d.get("marginSummary") or {}).get("accountValue") or 0)
    return out, av


def live_gate(c):
    """v79.1: بررسی زنده‌ی یک نامزد با یک درخواست clearinghouseState (Fail-closed).
    None = قبول؛ وگرنه دلیل: 'live_unchecked' (خواندن ناموفق/ارزش نامعتبر)، 'live_av' (ارزش زنده < MIN_LIVE_AV)، 'unreal_dd'.
    ارزش زنده و زیان باز هر دو روی همین یک نتیجه سنجیده می‌شوند. هر دو خاموش = بدون درخواست."""
    c["live_ok"] = False
    if MIN_LIVE_AV <= 0 and MAX_UNREAL_DD <= 0:
        c["live_ok"] = True
        return None
    try:
        pos_, av_ = fetch_positions(c["addr"])
        if not av_ > 0:
            raise ValueError("accountValue <= 0")
    except Exception as e:
        print(f"live check {short(c['addr'])}: {e!r}", file=sys.stderr)
        return "live_unchecked"
    c["live_av"] = av_
    if MIN_LIVE_AV > 0 and av_ < MIN_LIVE_AV:
        print(f"live AV reject {short(c['addr'])}: live={av_:,.0f} < {MIN_LIVE_AV:,.0f} (leaderboard={c.get('av', 0):,.0f})", file=sys.stderr)
        return "live_av"
    if MAX_UNREAL_DD > 0:
        c["unreal_dd"] = -sum(min(p_["upnl"], 0.0) for p_ in pos_.values()) / av_
        if c["unreal_dd"] > MAX_UNREAL_DD:
            return "unreal_dd"
    c["live_ok"] = True
    return None


def diff(old, new):
    """رویدادهای بین اسنپ‌شات قبلی و فعلی. برای افزایش/کاهش، مبنا = سایز در آخرین اعلان (ref)."""
    ev = []
    for coin, n in new.items():
        o = old.get(coin)
        if o is None:
            if n["value"] >= MIN_NOTIONAL:
                ev.append(("OPEN", coin, n, None))
            continue
        if (o["szi"] > 0) != (n["szi"] > 0):
            if max(o["value"], n["value"]) >= MIN_NOTIONAL:
                ev.append(("FLIP", coin, n, o))
            continue
        if o["value"] < MIN_NOTIONAL <= n["value"] and not o.get("ann"):   # قبلاً کوچک و اعلام‌نشده بود، حالا از آستانه گذشت
            ev.append(("OPEN", coin, n, None))
            continue
        ref = abs(o.get("ref", o["szi"]))
        ch = (abs(n["szi"]) - ref) / ref if ref else 0
        usd_ch = abs(abs(n["szi"]) - ref) * (n["value"] / abs(n["szi"]) if n["szi"] else 0)
        if abs(ch) >= CHANGE_PCT / 100 and usd_ch >= CHANGE_MIN_USD and max(o["value"], n["value"]) >= MIN_NOTIONAL:
            ev.append(("ADD" if ch > 0 else "REDUCE", coin, n, o))
    for coin, o in old.items():
        if coin not in new and (o["value"] >= MIN_NOTIONAL or o.get("ann")):   # ann = قبلاً اعلام شده؛ حتی اگر کوچک شده، بستنش اعلام می‌شود
            ev.append(("CLOSE", coin, None, o))
    return ev


def merge(old, new, events, opened=True):
    """اسنپ‌شات جدید. برای کوین‌های بدون رویداد، رکورد قبلی نگه داشته می‌شود تا state.json فقط
    هنگام رویداد تغییر کند (commitهای کمتر در GitHub). ref = سایز در آخرین اعلان، مبنای افزایش/کاهش."""
    hit = {e[1] for e in events}
    out = {}
    nowms = int(time.time() * 1000)
    for coin, n in new.items():
        o = old.get(coin)
        if o is None or coin in hit or (o["value"] < MIN_NOTIONAL <= n["value"]):
            if o and o.get("trade_id") and not n.get("trade_id"):
                n["trade_id"] = o["trade_id"]
            n["ref"] = n["szi"]
            n["ann"] = bool(coin in hit or n["value"] >= MIN_NOTIONAL or (o and o.get("ann")))
            if o is None:
                if opened:                                   # t0 = زمان دیده‌شدن (برای مدت نگهداری)؛ مبنای اولیه t0 ندارد
                    n["t0"] = nowms
            elif (o["szi"] > 0) != (n["szi"] > 0):
                n["t0"] = nowms
            elif o.get("t0"):
                n["t0"] = o["t0"]
            out[coin] = n
        else:
            out[coin] = o
    return out


# ------------------------------------------------------------------ formatting (فارسی)
def win_label():
    return f"{RANK_DAYS} روز"


def money(x):
    """مبلغ به فارسی (بدون علامت $ تا نمایش راست‌به‌چپ به‌هم نریزد)"""
    x = abs(x)
    if x >= 1e6:
        return f"{x / 1e6:.2f} میلیون دلار"
    if x >= 1e4:
        return f"{x / 1e3:.0f} هزار دلار"
    if x >= 1e3:
        return f"{x / 1e3:.1f} هزار دلار"
    return f"{x:.0f} دلار"


def px(x):
    return f"{x:.6g}"


def smoney(x):
    return ("+" if x >= 0 else "−") + money(x)


def mark_of(p):
    """قیمت فعلی تقریبی = ارزش پوزیشن ÷ سایز (بدون درخواست اضافی به API)"""
    return p["value"] / abs(p["szi"]) if p.get("szi") else 0.0


def dur_txt(sec):
    sec = int(max(sec, 0))
    d, r = divmod(sec, 86400)
    h, r = divmod(r, 3600)
    m = r // 60
    if d:
        return f"{d} روز و {h} ساعت"
    if h:
        return f"{h} ساعت و {m} دقیقه"
    return f"{m} دقیقه" if m else "کمتر از ۱ دقیقه"


def entry_gap_line(n, kind):
    """قابلیت ۶: قیمت فعلی در برابر قیمت ورود تریدر؛ مثبت = ورود الان برای تو بدتر از اوست"""
    mk = mark_of(n)
    if not mk or not n.get("entry"):
        return None
    worse = (mk / n["entry"] - 1) if n["szi"] > 0 else (1 - mk / n["entry"])
    base = "میانگین ورود او" if kind == "ADD" else "ورود او"
    if abs(worse) < 0.0005:
        return f"   💲 قیمت فعلی: {px(mk)} — تقریباً هم‌قیمت با {base}"
    word = "بدتر" if worse > 0 else "بهتر"
    return f"   💲 قیمت فعلی: {px(mk)} — ورود در این قیمت {abs(worse) * 100:.2f}٪ {word} از {base}"


def short(a):
    return a[:6] + "…" + a[-4:]


def side(szi):
    return "لانگ" if szi > 0 else "شورت"


def side_full(szi):
    return "لانگ (خرید)" if szi > 0 else "شورت (فروش)"


def lev_text(n):
    if not n.get("lev"):
        return ""
    kind = {"cross": "کراس", "isolated": "ایزوله"}.get(n.get("lt"), n.get("lt") or "")
    return f"{n['lev']} برابر ({kind})"


IR = timezone(timedelta(hours=3, minutes=30))     # وقت ایران


def clock(ms, sec=False):
    return datetime.fromtimestamp(ms / 1000, IR).strftime("%H:%M:%S" if sec else "%H:%M")


def when(addr, coin, kind, prev_scan, seen=()):
    """زمان واقعی معامله + نتیجه‌ی نهایی از fills. fillهایی که قبلاً در اعلانی آمده‌اند (seen) نادیده گرفته می‌شوند
    تا سود/زیان بستن با رویداد قبلی همان ارز جمع نشود.
    برمی‌گرداند (میلی‌ثانیه، دقیق؟، stats یا None، شناسه‌ی fillهای استفاده‌شده)"""
    try:
        fl = info({"type": "userFillsByTime", "user": addr, "startTime": int((prev_scan - 120) * 1000)})
        mine = [f for f in fl if f.get("coin") == coin and fid(f) not in seen]
        ts = [int(f["time"]) for f in mine]
        if ts:
            cl = [f for f in mine if "close" in str(f.get("dir", "")).lower() or float(f.get("closedPnl") or 0) != 0]
            sz = sum(abs(float(f["sz"])) for f in cl)
            stats = None
            if cl and sz > 0:
                stats = dict(pnl=sum(float(f.get("closedPnl") or 0) - float(f.get("fee") or 0) for f in cl),
                             exit=sum(float(f["px"]) * abs(float(f["sz"])) for f in cl) / sz, sz=sz)
            return (max(ts) if kind == "CLOSE" else min(ts), True, stats, [fid(f) for f in mine])
    except Exception as e:
        print(f"fills {short(addr)} {coin}: {e!r}", file=sys.stderr)
    return (int(time.time() * 1000), False, None, [])


def ev_when(st, addr, e, prev_scan, seen=()):
    """when() + جمع بستن‌های جزئیِ قبلی. v73: برای FLIP هم (قبلاً فقط CLOSE؛ و بعد جمع پاک می‌شد = سود قبلی گم می‌شد)"""
    t = when(addr, e[1], e[0], prev_scan, seen)
    return accum_merge(st, addr, e[1], t) if e[0] in ("CLOSE", "FLIP") else t


def summary(kind, coin, n, o, t, rank):
    """خط خلاصه: ارز + لانگ/شورت + مبلغ + ساعت + رتبه تریدر"""
    c = html.escape(coin)
    tail = f" · ساعت {clock(t[0])} · رتبه {rank}"
    if kind == "OPEN":
        return f"{'🟢' if n['szi'] > 0 else '🔴'} <b>{side(n['szi'])} جدید {c} · {money(n['value'])}</b>{tail}"
    if kind == "CLOSE":
        st = t[2] if len(t) > 2 else None
        res = f" · {'✅ سود' if st['pnl'] >= 0 else '❌ زیان'} {money(st['pnl'])}" if st else ""
        if st and st.get("flash"):
            return f"⚡️ <b>پوزیشن کوتاه {side(o['szi'])} {c} · {money(o['value'])}{res}</b>{tail}"
        return f"⚪️ <b>بستن {side(o['szi'])} {c} · {money(o['value'])}{res}</b>{tail}"
    if kind == "FLIP":
        return f"🔁 <b>{c}: از {side(o['szi'])} به {side(n['szi'])} · {money(n['value'])}</b>{tail}"
    ref = abs(o.get("ref", o["szi"]))
    pc = f" ({(abs(n['szi']) - ref) / ref * 100:+.0f}٪)" if ref else ""   # درصد تغییر نسبت به آخرین اعلان
    if kind == "ADD":
        return f"➕ <b>افزایش {side(n['szi'])} {c} · از {money(o['value'])} به {money(n['value'])}{pc}</b>{tail}"
    return f"➖ <b>کاهش {side(n['szi'])} {c} · از {money(o['value'])} به {money(n['value'])}{pc}</b>{tail}"


def details(kind, coin, n, o, av, t):
    c = html.escape(coin)
    cur = o if kind == "CLOSE" else n
    lines = [f"▫️ <b>{c}</b> — {side_full(cur['szi'])}"]
    if t[1]:
        lines.append(f"   🕒 زمان معامله: ساعت {clock(t[0], True)} (به وقت ایران)")
    else:
        lines.append(f"   🕒 زمان تشخیص: ساعت {clock(t[0])} (به وقت ایران؛ معامله تا ۱ دقیقه زودتر انجام شده)")
    if kind == "OPEN":
        lines.append("   یعنی روی «بالا رفتن» قیمت شرط بسته" if n["szi"] > 0 else "   یعنی روی «پایین آمدن» قیمت شرط بسته")
    if kind == "CLOSE":
        st = t[2] if len(t) > 2 else None
        lines.append(f"   حجم پوزیشن: {money(o['value'])} · قیمت ورود: {px(o['entry'])}")
        if st and st.get("flash"):
            lines.append(f"   ⚡️ بین دو اسکن باز و بسته شد (ربات ندیدش)؛ مدت نگهداری: {dur_txt(max(t[0] - st['open_ms'], 0) / 1000)}")
        elif o.get("t0"):
            lines.append(f"   ⏱ مدت نگهداری: {dur_txt((t[0] - o['t0']) / 1000)} (از زمانی که ربات پوزیشن را دید)")
        if st:
            win = st["pnl"] >= 0
            lines.append(f"   قیمت خروج: {px(st['exit'])}")
            lines.append(f"   {'✅ سود' if win else '❌ زیان'} نهایی (بعد از کارمزد خروج): {money(st['pnl'])}"
                         + (f" ({100 * st['pnl'] / o['value']:+.1f}٪ از حجم)" if o["value"] else ""))
            if o.get("lev") and o["value"]:
                lines.append(f"   📊 بازده روی مارجین: {100 * st['pnl'] / (o['value'] / o['lev']):+.0f}٪ (تقریبی، اهرم {lev_text(o)})")
        else:
            pl = "سود" if o["upnl"] >= 0 else "زیان"
            lines.append(f"   {pl} باز در آخرین مشاهده: {money(o['upnl'])} (تقریبی؛ نتیجه‌ی نهایی دریافت نشد)")
        return "\n".join(lines)
    share = f" ({100 * n['value'] / av:.0f}٪ از حساب)" if av else ""
    lines.append(f"   حجم پوزیشن: {money(n['value'])}{share}")
    if n.get("lev"):
        lines.append(f"   سرمایه‌ی درگیر (مارجین): حدود {money(n['value'] / n['lev'])} · اهرم {lev_text(n)}")
    lines.append(f"   قیمت ورود: {px(n['entry'])}")
    if kind in ("OPEN", "ADD", "FLIP"):
        g = entry_gap_line(n, kind)
        if g:
            lines.append(g)
    if n.get("liq"):
        d = abs(n["liq"] - n["entry"]) / n["entry"] * 100 if n["entry"] else 0
        lines.append(f"   قیمت تصفیه (لیکوئید): {px(n['liq'])} — {d:.0f}٪ فاصله از ورود")
    if kind in ("ADD", "REDUCE", "FLIP") and o:
        lines.append(f"   حجم قبلی: {money(o['value'])}")
    if kind == "FLIP" and len(t) > 2 and t[2] and t[2].get("pnl") is not None:       # v74: نتیجه‌ی سمتِ بسته‌شده (با جمع بستن‌های جزئیِ قبلی)
        fs = t[2]
        lines.append(f"   {'✅ سود' if fs['pnl'] >= 0 else '❌ زیان'} سمت قبلی (بعد از کارمزد خروج): {money(fs['pnl'])}"
                     + (f" · قیمت خروج: {px(fs['exit'])}" if fs.get("exit") else ""))
    return "\n".join(lines)


def _label(e):
    k = e[0]
    if k == "OPEN":
        return "لانگ جدید" if e[2]["szi"] > 0 else "شورت جدید"
    return {"CLOSE": "بستن", "FLIP": "معکوس", "ADD": "افزایش", "REDUCE": "کاهش"}[k]


def age_days(t):
    """سابقه (روز) به‌صورت زنده از زمان اولین نقطه‌ی تاریخچه؛ برای stateهای قدیمی به hist_days برمی‌گردد."""
    if t.get("first"):
        return max((time.time() * 1000 - t["first"]) / 86400000, 0)
    return t.get("hist_days")


def age_txt(t):
    d = age_days(t)
    if d is None:
        return ""
    d = int(d)
    if d >= 365:
        return f"{d:,} روز (≈{d / 365:.1f} سال)"
    if d >= 60:
        return f"{d:,} روز (≈{d / 30.4:.0f} ماه)"
    return f"{d:,} روز"


def roi_txt(r):
    return f"{100 * r:+,.0f}٪"


def perf_line(t, sep=" · "):
    """خط عملکرد مشترک بین پیام شروع، /traders و اعلان‌ها: سود، بازده و سابقه‌ی تریدر"""
    if t.get("pnl") is None:
        a = age_txt(t)
        return f"🗓 سابقه‌ی حساب: {a}" if a else ""
    p = t["pnl"]
    parts = [f"{'✅ سود' if p >= 0 else '❌ زیان'} {win_label()}: {money(p)}",
             f"📈 بازده: {roi_txt(t['roi'])}"]
    if t.get("mdd") is not None:
        parts.append(f"📉 افت: {100 * t['mdd']:.0f}٪" + ("~" if t.get("coarse") else ""))
    if abs(t.get("flow_pct") or 0) >= 0.5:
        parts.append(f"💸 واریز/برداشت خالص ≈ {100 * t['flow_pct']:+.0f}٪ حساب (بازده تعدیل‌شده)")
    a = age_txt(t)
    if a:
        parts.append(f"🗓 سابقه‌ی حساب: {a}")
    return sep.join(parts)


TRADE_LINKS_MAX = 300                                   # v69: سقف نگاشت OPEN→message_id در state (قبلاً بی‌نهایت رشد می‌کرد)
_DELIVERED = deque(maxlen=2000)                          # (رویداد، چت) هایی که تحویل شده؛ دوباره‌تلاشِ بعدی به چت موفق تکراری نفرستد
_DELIVERED_SET = set()


def _mark_delivered(k):
    if len(_DELIVERED) == _DELIVERED.maxlen:
        _DELIVERED_SET.discard(_DELIVERED[0])
    _DELIVERED.append(k)
    _DELIVERED_SET.add(k)


def _tg_send_one(chat, text, silent=False, reply_to=None):
    """یک پیام (با تکه‌بندی زیر حد تلگرام). خطای ۴۰۰ (HTML نامعتبر): همان تکه بدون قالب. message_id اولین تکه یا None؛ در شکست raise"""
    chunks = [text[i:i + 3800] for i in range(0, len(text), 3800)] or [""]
    first_id = None
    for i, ch in enumerate(chunks):
        payload = {"chat_id": chat, "text": ch, "parse_mode": "HTML", "disable_web_page_preview": True, "disable_notification": silent}
        if reply_to and i == 0:
            payload["reply_to_message_id"] = reply_to
            payload["allow_sending_without_reply"] = True
        try:
            r = post_json(f"https://api.telegram.org/bot{TOKEN}/sendMessage", payload)
        except urllib.error.HTTPError as ex:
            if ex.code != 400:
                raise
            payload.pop("parse_mode")
            payload["text"] = html.unescape(re.sub(r"</?[a-zA-Z][^>]*>", "", ch))
            r = post_json(f"https://api.telegram.org/bot{TOKEN}/sendMessage", payload)
        if i == 0:
            first_id = ((r or {}).get("result") or {}).get("message_id")
    return first_id


def send_trade_events(blocks, total, st, silent=False):
    """Send OPEN/CLOSE lifecycle messages separately so CLOSE can reply to its OPEN."""
    if DRY_RUN or not TOKEN or not CHAT_IDS:
        return send(fmt_scan_msg(blocks, total), silent=silent)
    ok_any = True
    links = st.setdefault("trade_messages", {})
    for addr, tr, evs, av, old, new in blocks:
        for e in evs:
            one = [(addr, tr, [e], av, old, new)]
            msg = fmt_scan_msg(one, total)
            kind, coin, n, o = e[:4]
            rec = o if kind == "CLOSE" else (o if kind == "FLIP" else n) or {}
            tid = rec.get("trade_id") or f"{addr[:8]}-{coin}-unknown"
            new_tid = (n or {}).get("trade_id") if kind in ("OPEN", "FLIP") else None
            if "🆔 شناسه معامله" not in msg and not str(tid).endswith("-unknown"):   # v75: یک خط شناسه؛ «unknown» نمایش داده نمی‌شود
                msg += f"\n🆔 شناسه معامله: <code>{html.escape(str(tid))}</code>"
            key = f"{addr}:{coin}:{tid}"
            sent_for_all = True
            for chat in CHAT_IDS:
                dk = (key, kind, str(chat))
                if dk in _DELIVERED_SET:                 # قبلاً به این چت رفته؛ دوباره‌تلاش برای چت‌های دیگر است
                    continue
                prev_id = (links.get(key) or {}).get(str(chat)) if kind in ("CLOSE", "FLIP") else None
                try:
                    mid = _tg_send_one(chat, msg, silent, prev_id)
                    _mark_delivered(dk)
                    if kind == "OPEN" and mid:
                        links.setdefault(key, {})[str(chat)] = mid
                    elif kind == "FLIP" and mid and new_tid:
                        links.setdefault(f"{addr}:{coin}:{new_tid}", {})[str(chat)] = mid
                except Exception as ex:
                    sent_for_all = False
                    print("telegram trade event error:", repr(ex), file=sys.stderr)
            if sent_for_all and kind in ("CLOSE", "FLIP"):
                links.pop(key, None)                     # معامله بسته شد؛ دیگر reply لازم نیست
            ok_any = ok_any and sent_for_all
    while len(links) > TRADE_LINKS_MAX:                  # قدیمی‌ترین‌ها (ترتیب درج) حذف می‌شوند
        links.pop(next(iter(links)))
    return ok_any


def fmt_scan_msg(blocks, total):
    """یک پیام تجمیعی برای کل رویدادهای این بررسی: شمارش، خلاصه‌ی هر رویداد، سپس جزئیات هر تریدر"""
    evs = [(b[1], e) for b in blocks for e in b[2]]
    cnt = {}
    for _, e in evs:
        cnt[_label(e)] = cnt.get(_label(e), 0) + 1
    lines = [f"📣 <b>{len(evs)} رویداد از {len(blocks)} تریدر</b> (از {total} تریدر دنبال‌شده)",
             " · ".join(f"{v} {k}" for k, v in cnt.items())] + cluster_lines(scan_clusters(blocks)) + [""]
    for tr, e in evs:                                   # خلاصه‌ی هر رویداد در یک خط
        lines.append(summary(e[0], e[1], e[2], e[3], e[4], tr.get("rank", "—")))
    lines += ["", "━━━━━━━━━━"]
    for addr, tr, ev5, av, _, _ in blocks:
        name = f" «{html.escape(tr['name'])}»" if tr.get("name") else ""
        gone = " (خارج از فهرست؛ فقط تا بستن پوزیشن دنبال می‌شود)" if tr.get("dropped") else ""
        lines += ["", f"👤 <b>تریدر رتبه {tr.get('rank', '—')}</b>{name}{gone}"]
        if tr.get("pnl") is not None:
            lines.append(perf_line(tr, "\n"))             # هر مورد عملکرد در یک خط جدا
            lines.append(f"ارزش حساب: {money(av or tr['av'])}")
            lines += [x.strip() for x in trades_txt(tr).split(" · ") if x.strip()]
            if tr.get("wr") is not None:                  # آمار کیفیت معامله (از فیلترهای جدید)
                pf = "بدون زیان" if tr["pf"] >= 99 else f"{tr['pf']:.2f}"
                lines.append(f"🎯 Win rate: {100 * tr['wr']:.0f}٪")                 # v75: هر مورد در یک خط جدا
                lines.append(f"Profit Factor: {pf}")
                lines.append(f"بزرگ‌ترین سفارش: {100 * tr['conc']:.0f}٪ سود")
                if tr.get("rate") is not None:
                    lines.append(f"{tr['rate']:.0f} سفارش/روز")
            if tr.get("dl") and tr["dl"][0] >= 3:
                z_ = tr["dl"]
                lines.append(f"⏱ تأخیر ورود: میانگین فاصله {z_[1] / z_[0]:.1f} bps · جهت‌دار {z_[2] / z_[0]:+.1f} bps (مثبت = به ضرر کپی‌کننده) · {100 * z_[3] / z_[0]:.0f}٪ نامطلوب ({z_[0]} ورود)")
            if tr.get("hold_med") is not None and tr.get("hold_n", 0) >= 3:
                lines.append(f"⏳ مدت نگهداری (میانه): {dur_txt(tr['hold_med'] * 60)} ({tr['hold_n']} پوزیشن)")
            if tr.get("sharpe") is not None or tr.get("cons") is not None or tr.get("fwd_n"):
                lines.append("📐 " + " · ".join(x for x in (
                    f"Sharpe: {tr['sharpe']:.1f}" if tr.get("sharpe") is not None else "",
                    f"پایداری: {100 * tr['cons']:.0f}٪" if tr.get("cons") is not None else "",
                    f"فوروارد: {100 * tr['fwd_m']:+.2f}٪/پوزیشن ({tr['fwd_n']})" if tr.get("fwd_n") else "") if x))
        for k, c, n, o, t in ev5:
            lines += ["", details(k, c, n, o, av, t)]
            tid = (n or o or {}).get("trade_id")
            if tid:
                lines.append(f"🆔 شناسه معامله: <code>{html.escape(str(tid))}</code>")
        lines.append(f"آدرس: <code>{addr}</code>")
    return "\n".join(lines)


def trades_txt(t):
    out = ""
    n = t.get("trades")
    if n:
        out += f" · سفارش‌های {win_label()}: {n:,}" + ("+" if t.get("tcap") else "")
    a = t.get("all_n")
    if a:
        out += f" · کل سفارش‌ها (۱۰۰۰۰ fill اخیر): {a:,}" + ("+" if t.get("all_cap") else "")
        if t.get("first_trade"):
            out += f" (اولین معامله: {time.strftime('%Y-%m-%d', time.gmtime(t['first_trade'] / 1000))})"
    return out


# ------------------------------------------------------------------ اجماع / جریان هم‌زمان + حالت اعلان
FLOW_SNAPS = deque()        # (زمان، {addr: {coin: szi}}, {coin: قیمت}) فقط در حافظه
FLOW_LAST = {}              # (coin, side, kind) -> زمان آخرین اعلان


def mode_now(st):
    m = (st.get("mode") or ALERT_MODE)
    return m if m in MODES else "all"


def visible_blocks(blocks, mode):
    """حالت closes: OPEN/ADD پنهان. تریدر خارج‌شده از فهرست (dropped): فقط CLOSE/FLIP اعلان می‌شود (DROPPED_CLOSE_ONLY).
    state همچنان با همه‌ی رویدادها به‌روز می‌شود (commit روی blocks کامل است)."""
    out = []
    for b in blocks:
        ev = b[2]
        if mode == "closes":
            ev = [e for e in ev if e[0] not in QUIET_KINDS]
        if DROPPED_CLOSE_ONLY and (b[1] or {}).get("dropped"):
            ev = [e for e in ev if e[0] in ("CLOSE", "FLIP")]
        if ev:
            out.append((b[0], b[1], ev) + tuple(b[3:]))
    return out


def silent_for(blocks, mode):
    return mode == "quiet" and all(e[0] in QUIET_KINDS for b in blocks for e in b[2])


def scan_clusters(blocks):
    """چند تریدر در همین اسکن، هم‌جهت روی یک ارز: [(coin, side, cls, تعداد, مجموع دلار)]  cls = DROP | RISE"""
    g = {}
    for b in blocks:
        addr = b[0]
        for e in b[2]:
            k, coin, n, o = e[0], e[1], e[2], e[3]
            if k in ("CLOSE", "REDUCE", "FLIP"):
                szi, cls = o["szi"], "DROP"
                usd = o["value"] - (n["value"] if (n and k == "REDUCE") else 0)
            elif k in ("OPEN", "ADD"):
                szi, cls = n["szi"], "RISE"
                usd = n["value"] - (o["value"] if o else 0)
            else:
                continue
            d = g.setdefault((coin, 1 if szi > 0 else -1, cls), {})
            d[addr] = d.get(addr, 0) + usd
    return [(c, sd, cls, len(d), sum(d.values())) for (c, sd, cls), d in g.items() if len(d) >= FLOW_MIN_TRADERS]


def cluster_lines(clusters):
    out = []
    for coin, sd, cls, n, usd in sorted(clusters, key=lambda x: -x[4]):
        what = "بستند یا کم کردند" if cls == "DROP" else "باز کردند یا زیاد کردند"
        out.append(f"🚨 <b>{n} تریدر هم‌زمان {side(sd)} {html.escape(coin)} را {what}</b> · مجموع {money(usd)}")
    return out


def flow_record(fetched, now):
    snap, px = {}, {}
    for a, ps in fetched.items():
        snap[a] = {c: p["szi"] for c, p in ps.items()}
        for c, p in ps.items():
            if p["szi"]:
                px[c] = p["value"] / abs(p["szi"])
    FLOW_SNAPS.append((now, snap, px))
    while FLOW_SNAPS and FLOW_SNAPS[0][0] < now - FLOW_WINDOW - 120:
        FLOW_SNAPS.popleft()


def flow_detect(now):
    """مقایسه‌ی سایز تجمیعی (به واحد ارز، نه دلار؛ تا تکان قیمت جعلی نسازد) با قدیمی‌ترین اسنپ‌شات پنجره،
    فقط روی تریدرهایی که در هر دو اسنپ‌شات هستند."""
    if len(FLOW_SNAPS) < 2:
        return []
    t1, s1, px1 = FLOW_SNAPS[-1]
    base = next((x for x in FLOW_SNAPS if x[0] >= now - FLOW_WINDOW), None)
    if base is None or base is FLOW_SNAPS[-1]:
        return []
    t0, s0, _ = base
    common = set(s0) & set(s1)
    coins = {c for a in common for c in list(s0[a]) + list(s1[a])}
    out = []
    for c in coins:
        px = px1.get(c)
        if not px:
            continue
        for sd in (1, -1):
            z0 = {a: max(sd * s0[a].get(c, 0), 0) for a in common}
            z1 = {a: max(sd * s1[a].get(c, 0), 0) for a in common}
            tot0, tot1 = sum(z0.values()), sum(z1.values())
            big0 = lambda a: z0[a] * px >= MIN_NOTIONAL
            big1 = lambda a: z1[a] * px >= MIN_NOTIONAL
            down = [a for a in common if big0(a) and z1[a] <= z0[a] * 0.9]
            closed = [a for a in down if z1[a] == 0]
            up = [a for a in common if big1(a) and z1[a] >= z0[a] * 1.1]
            fresh = [a for a in up if not big0(a)]
            pct = (tot1 - tot0) / tot0 * 100 if tot0 else None
            usd = abs(tot1 - tot0) * px
            mv = lambda lst: [(a, z0[a] * px, z1[a] * px) for a in lst]
            if tot1 < tot0:
                cl_usd = sum(z0[a] * px for a in closed)
                if len(closed) >= FLOW_MIN_TRADERS and cl_usd >= FLOW_MIN_USD:
                    out.append(dict(kind="DROP", coin=c, side=sd, trig="cluster", n=len(closed), movers=mv(down), tot0=tot0, tot1=tot1, px=px, pct=pct, usd=max(usd, cl_usd), mins=(now - t0) / 60))
                elif pct is not None and -pct >= FLOW_DROP_PCT and usd >= FLOW_MIN_USD and len(down) >= 2:
                    out.append(dict(kind="DROP", coin=c, side=sd, trig="agg", n=len(closed), movers=mv(down), tot0=tot0, tot1=tot1, px=px, pct=pct, usd=usd, mins=(now - t0) / 60))
            elif tot1 > tot0:
                fr_usd = sum(z1[a] * px for a in fresh)
                if len(fresh) >= FLOW_MIN_TRADERS and fr_usd >= FLOW_MIN_USD:
                    out.append(dict(kind="RISE", coin=c, side=sd, trig="cluster", n=len(fresh), movers=mv(up), tot0=tot0, tot1=tot1, px=px, pct=pct, usd=max(usd, fr_usd), mins=(now - t0) / 60))
                elif pct is not None and pct >= FLOW_DROP_PCT and usd >= FLOW_MIN_USD and len(up) >= 2:
                    out.append(dict(kind="RISE", coin=c, side=sd, trig="agg", n=len(fresh), movers=mv(up), tot0=tot0, tot1=tot1, px=px, pct=pct, usd=usd, mins=(now - t0) / 60))
    return out


def flow_alerts(now, mode):
    res = []
    for al in flow_detect(now):
        if now - FLOW_LAST.get((al["coin"], al["side"], al["kind"]), 0) < FLOW_COOLDOWN:
            continue
        if al["kind"] == "RISE" and mode == "closes":
            continue
        res.append(al)
    return sorted(res, key=lambda x: -x["usd"])[:6]


def fmt_flow(alerts, tr):
    lines = ["🚨 <b>جریان هم‌زمان تریدرها</b>"]
    for al in alerts:
        down = al["kind"] == "DROP"
        sd = side(al["side"])
        what = "بستند یا کم کردند" if down else "باز کردند یا زیاد کردند"
        chg = f" ({al['pct']:+.0f}٪)" if al["pct"] is not None else " (از صفر)"
        lines.append(f"{'🔻' if down else '🔺'} <b>{sd} {html.escape(al['coin'])}: {len(al['movers'])} تریدر {what}</b>"
                     f" · مجموع از {money(al['tot0'] * al['px'])} به {money(al['tot1'] * al['px'])}{chg} · {al['mins']:.0f} دقیقه‌ی اخیر")
    return "\n".join(lines)


def fmt_heartbeat(n_traders, n_closing=0):
    extra = f" (فعال در فهرست: {n_traders - n_closing} · فقط تا بستن پوزیشن: {n_closing})" if n_closing else ""
    return f"✅ ربات زنده است · ساعت {clock(int(time.time() * 1000))} · {n_traders} تریدر بررسی شد{extra}؛ رویداد جدیدی نبود."


def fmt_start(top, total, passed):
    lines = ["🚀 <b>ردیاب تریدرهای پرسود Hyperliquid شروع شد</b>",
             f"از {total:,} تریدر لیدربرد، {passed} نفر فیلتر کیفیت را رد کردند و {len(top)} نفر برتر (امتیاز = سود {win_label()}، بازده تعدیل‌شده، بازده نسبت به افت و کیفیت معامله؛ حداقل {MIN_TRADES} سفارش، {MIN_HISTORY_DAYS} روز سابقه و بدون تریدرهای همبستگی بالا) دنبال می‌شوند.",
             "۱۰ نفر اول (با سابقه‌ی حساب و بازده دوره):", ""]
    for t in top[:10]:
        nm = f" «{html.escape(t['name'])}»" if t.get("name") else ""
        lines.append(
            f"{t['rank']}) <code>{short(t['addr'])}</code>{nm}\n"
            f"   {perf_line(t)}\n"
            f"   ارزش حساب: {money(t['av'])}{trades_txt(t)}\n"
        )
    if len(top) > 10:
        lines.append(f"… و {len(top) - 10} نفر دیگر (فهرست کامل با سابقه: /traders)")
    every = f"{SCAN_EVERY // 60} دقیقه" if SCAN_EVERY >= 60 else f"{SCAN_EVERY} ثانیه"
    hb = (f" اگر چیزی نباشد، هر {HEARTBEAT_MIN:g} دقیقه یک پیام بی‌صدای «ربات زنده است» می‌آید." if HEARTBEAT_MIN > 0 else "")
    lines += ["", f"هر {every} پوزیشن‌ها بررسی می‌شود؛ هر خرید/فروش/بستن با زمان و مبلغ اعلام می‌شود.{hb} "
              f"پوزیشن‌های کمتر از {money(MIN_NOTIONAL)} نادیده گرفته می‌شوند (مگر پوزیشنی که قبلاً اعلام شده؛ بستنش حتماً اعلام می‌شود).",
              "⚠️ این ربات فقط اطلاع می‌دهد. سود گذشته‌ی یک تریدر ضمانت سود آینده نیست و قیمت ورود تو با تأخیر از او بدتر خواهد بود."]
    return "\n".join(lines)


# ------------------------------------------------------------------ شبکه‌ی ایمنی بستن: تشخیص از روی fills
CLOSES_SRC = {"snapshot": 0, "fills": 0}          # شمارنده‌ی حافظه‌ای از آخرین اجرا (برای /status)


def fills_closes(fills, min_usd):
    """از لیست fillهای یک تریدر، بستن‌های کاملِ پوزیشن را بیرون می‌کشد (بدون نیاز به state).
    بستن کامل = fillی که startPosition ≠ 0 دارد و بعد از آن پوزیشن صفر می‌شود؛ معکوس‌شدن (Long > Short) هم
    «بستن سمت قبلی» حساب می‌شود (فقط سهمِ بسته‌کننده‌ی همان fill). برمی‌گرداند:
    [(coin, o, (ms, True, stats, ids))] با o = رکورد شبه‌پوزیشن برای نمایش با همان قالب بستنِ عادی."""
    out, by_coin = [], {}
    for f in sorted(fills, key=lambda f: int(f.get("time", 0))):
        c = f.get("coin") or ""
        if c.startswith("@") or "/" in c:             # spot
            continue
        by_coin.setdefault(c, []).append(f)
    for c, fs in by_coin.items():
        ep, ep_open = [], None                         # fillهای «دوره»ی جاری پوزیشن + زمان بازشدنش (اگر داخل بازه دیده شد)
        for f in fs:
            try:
                start = float(f.get("startPosition") or 0)
                sz = abs(float(f["sz"]))
            except (KeyError, TypeError, ValueError):
                continue
            signed = sz if str(f.get("side", "")).upper() == "B" else -sz
            if abs(start) < 1e-12:
                ep, ep_open = [], int(f.get("time") or 0) or None   # دوره‌ی تازه (باز شدن از صفر)
            ep.append(f)
            if abs(start) <= 1e-12:
                continue
            after = start + signed
            flat = abs(after) <= 1e-9 * max(1.0, abs(start))
            flip = (not flat) and (start > 0) != (after > 0)
            if not (flat or flip):
                continue
            try:
                part = {}                              # id(fill) -> سهم بسته‌کننده‌ی آن fill (۱ = کامل)
                for x in ep:
                    if "close" in str(x.get("dir", "")).lower() or float(x.get("closedPnl") or 0) != 0:
                        part[id(x)] = 1.0
                if flip and sz > 0:
                    part[id(f)] = min(abs(start) / sz, 1.0)   # فقط بخشی از fill که سمت قبلی را بست
                cl = [x for x in ep if id(x) in part]
                wsz = [abs(float(x["sz"])) * part[id(x)] for x in cl]
                csz = sum(wsz)
                if csz > 0:
                    exit_px = sum(float(x["px"]) * w for x, w in zip(cl, wsz)) / csz
                    is_long = start > 0
                    gross = sum(float(x.get("closedPnl") or 0) for x in cl)
                    fee = sum(float(x.get("fee") or 0) * part[id(x)] for x in cl)
                    entry = exit_px - gross / csz if is_long else exit_px + gross / csz
                    value = csz * exit_px
                    if value >= min_usd:
                        stats = dict(pnl=gross - fee, exit=exit_px, sz=csz)
                        if ep_open and ep_open <= int(f["time"]):
                            stats["open_ms"] = ep_open        # باز شدن هم داخل بازه‌ی fills بوده (برای تشخیص پوزیشن کوتاه)
                        o = dict(szi=csz if is_long else -csz, entry=entry, value=value, upnl=0.0, lev=None, lt=None, liq=None, ann=True)
                        out.append((c, o, (int(f["time"]), True, stats, [fid(x) for x in cl])))
            except (KeyError, TypeError, ValueError):
                pass
            ep, ep_open = [], (int(f.get("time") or 0) or None) if flip else None
    return out


ACCUM_MAX_FILLS, ACCUM_MAX_KEYS, ACCUM_TTL_S = 60, 80, 14 * 86400   # v73: عمر ۳ روز → ۱۴ روز (پوزیشنِ بازِ چندروزه جمعش پاک نشود)


def fills_open_partials(fills):
    """v72: بستن‌های جزئیِ پوزیشنی که در پایان این بازه‌ی fills هنوز باز است (صفر/معکوس نشده).
    {coin: (open_ms یا None, [رکورد fill بسته‌کننده])}. برای جمع‌کردن سود بستن‌های چندمرحله‌ای بین چند sweep."""
    out, by_coin = {}, {}
    for f in sorted(fills, key=lambda f: int(f.get("time", 0))):
        c = f.get("coin") or ""
        if c.startswith("@") or "/" in c:
            continue
        by_coin.setdefault(c, []).append(f)
    for c, fs in by_coin.items():
        ep, ep_open = [], None
        for f in fs:
            try:
                start = float(f.get("startPosition") or 0)
                sz = abs(float(f["sz"]))
            except (KeyError, TypeError, ValueError):
                continue
            signed = sz if str(f.get("side", "")).upper() == "B" else -sz
            if abs(start) < 1e-12:
                ep, ep_open = [], int(f.get("time") or 0) or None
            ep.append(f)
            if abs(start) <= 1e-12:
                continue
            after = start + signed
            flat = abs(after) <= 1e-9 * max(1.0, abs(start))
            flip = (not flat) and (start > 0) != (after > 0)
            if flat or flip:
                ep, ep_open = [], (int(f.get("time") or 0) or None) if flip else None
        recs = []
        for x in ep:
            try:
                if "close" in str(x.get("dir", "")).lower() or float(x.get("closedPnl") or 0) != 0:
                    recs.append(dict(id=fid(x), t=int(x["time"]), sz=abs(float(x["sz"])), px=float(x["px"]),
                                     pnl=float(x.get("closedPnl") or 0), fee=float(x.get("fee") or 0)))
            except (KeyError, TypeError, ValueError):
                continue
        if recs:
            out[c] = (ep_open, recs)
    return out


def accum_add(st, addr, coin, open_ms, recs, now):
    acc = st.setdefault("close_accum", {})
    k = f"{addr}:{coin}"
    a = acc.get(k)
    if a and open_ms and a.get("open_ms") and a["open_ms"] != open_ms:
        a = None                                       # دوره‌ی (چرخه‌ی) تازه‌ی پوزیشن؛ جمع قبلی کهنه است
    if not a:
        a = {"open_ms": open_ms, "fills": [], "ms": 0}
    if open_ms and not a.get("open_ms"):
        a["open_ms"] = open_ms
    have = {x["id"] for x in a["fills"]}
    for r in recs:
        if r["id"] not in have:                        # هم‌پوشانی ۶۰ ثانیه‌ای دوباره نشمرد
            a["fills"].append(r)
            have.add(r["id"])
    a["fills"] = sorted(a["fills"], key=lambda x: x["t"])[-ACCUM_MAX_FILLS:]
    a["ms"] = int(now * 1000)
    acc[k] = a
    for kk in [kk for kk, v in acc.items() if int(now * 1000) - int(v.get("ms", 0)) > ACCUM_TTL_S * 1000]:
        acc.pop(kk, None)
    if len(acc) > ACCUM_MAX_KEYS:
        for kk in sorted(acc, key=lambda x: acc[x].get("ms", 0))[:len(acc) - ACCUM_MAX_KEYS]:
            acc.pop(kk, None)


def accum_merge(st, addr, coin, t):
    """سود/قیمت خروجِ نهایی = fill(های) بستن + بستن‌های جزئیِ قبلیِ ذخیره‌شده (بدون شمارش دوباره‌ی یک fill)"""
    a = (st.get("close_accum") or {}).get(f"{addr}:{coin}")
    if not a or not t or len(t) < 4 or not t[2]:
        return t
    ms, exact, stats, ids = t
    have = set(ids)
    open_ms = stats.get("open_ms")
    extra = [x for x in a["fills"] if x["id"] not in have and x["t"] <= ms and (not open_ms or x["t"] >= open_ms)]
    if not extra:
        return t
    sz0 = float(stats.get("sz") or 0)
    esz = sum(x["sz"] for x in extra)
    new = dict(stats, pnl=stats["pnl"] + sum(x["pnl"] - x["fee"] for x in extra), merged=len(extra))
    if sz0 + esz > 0 and sz0 > 0:
        new["exit"] = (stats["exit"] * sz0 + sum(x["px"] * x["sz"] for x in extra)) / (sz0 + esz)
        new["sz"] = sz0 + esz
    return (ms, exact, new, list(ids) + [x["id"] for x in extra])


def accum_drop(st, addr, coin, upto_ms=None):
    """بعد از اعلان موفق بستن: fillهای جمع‌شده تا آن لحظه پاک می‌شوند (upto_ms=None: همه)"""
    acc = st.get("close_accum") or {}
    k = f"{addr}:{coin}"
    a = acc.get(k)
    if not a:
        return
    if upto_ms is not None:
        a["fills"] = [x for x in a["fills"] if x["t"] > upto_ms]
    else:
        a["fills"] = []
    if not a["fills"]:
        acc.pop(k, None)


def fills_sweep(st, now):
    """شبکه‌ی ایمنی: fillهای تریدرها را از آخرین بررسی می‌خواند و بستن‌های کاملِ اعلام‌نشده را می‌فرستد.
    در حالت حلقه، تریدرها نوبتی و تکه‌تکه بررسی می‌شوند (هر تریدر تقریباً هر FILLS_EVERY ثانیه) تا کل وزن API
    یک‌جا مصرف نشود و اسکن پوزیشن‌ها معطل نماند. بستن‌هایی را که اسنپ‌شات قبلاً اعلام کرده نادیده می‌گیرد."""
    if not FILLS_SWEEP:
        return
    addrs = sorted(st["traders"])
    if not addrs:
        return
    if BG:
        k = max(1, math.ceil(len(addrs) * SCAN_EVERY / max(FILLS_EVERY, SCAN_EVERY)))
        cur = int(st.get("fills_cur", 0)) % len(addrs)
        batch = [addrs[(cur + i) % len(addrs)] for i in range(min(k, len(addrs)))]
        st["fills_cur"] = (cur + len(batch)) % len(addrs)
    else:
        if now - st.get("fills_run", 0) < FILLS_EVERY:
            return
        batch = addrs
    st["fills_run"] = now
    fts = st.setdefault("fts", {})
    cl_ann = st.setdefault("cl_ann", {})
    blocks, upd = [], {}
    for addr in batch:
        tr = st["traders"][addr]
        t0 = fts.get(addr)
        if t0 is None:                                 # اولین بار: فقط از «الان» شروع کن، گذشته اعلام نشود
            upd[addr] = int(now * 1000)
            continue
        try:
            fl = info({"type": "userFillsByTime", "user": addr, "startTime": max(int(t0) - 60_000, 0)})
        except Exception as e:
            print(f"fills sweep {short(addr)}: {e!r}", file=sys.stderr)
            continue
        finally:
            time.sleep(0.2)
        if not isinstance(fl, list):
            continue
        if fl:
            upd[addr] = max(int(f.get("time", 0)) for f in fl)
        seen = set(st.setdefault("seen", {}).get(addr, []))
        ev5 = []
        for c, o, t in fills_closes(fl, MIN_NOTIONAL):
            if any(i in seen for i in t[3]):           # قبلاً (با اسنپ‌شات) اعلام شده
                continue
            if t[0] <= int(t0) - 60_000:
                continue
            if t[0] <= int(cl_ann.get(f"{addr}:{c}") or 0):   # اسنپ‌شات بستنِ همین ارز را بعد از این fill اعلام کرده (حتی اگر شناسه‌ی fillها را نگرفته بود)
                continue
            rec = (st["pos"].get(addr) or {}).get(c)
            if not rec and t[2].get("open_ms"):          # اسنپ‌شات هیچ‌وقت این پوزیشن را باز ندید: بین دو اسکن باز و بسته شده
                t[2]["flash"] = True
            ev5.append(("CLOSE", c, None, rec if rec else o, accum_merge(st, addr, c, t)))
        try:                                           # v72: بستن‌های جزئیِ پوزیشن‌های هنوز-باز ذخیره می‌شود (برای سود نهایی)
            for c_, (open_ms_, recs_) in fills_open_partials(fl).items():
                if (st["pos"].get(addr) or {}).get(c_):
                    accum_add(st, addr, c_, open_ms_, recs_, now)
        except Exception as e_:
            print(f"accum {short(addr)}: {e_!r}", file=sys.stderr)
        if ev5:
            blocks.append((addr, tr, ev5, tr.get("av"), {}, {}))
    if blocks and send_trade_events(blocks, len(st["traders"]), st, silent=False):
        nowms = int(time.time() * 1000)
        for addr, tr, ev5, av, _, _ in blocks:
            used = [x for e in ev5 for x in e[4][3]]
            st.setdefault("seen", {})[addr] = (st["seen"].get(addr, []) + used)[-200:]
            for k_, c, n, o, t in ev5:
                (st["pos"].get(addr) or {}).pop(c, None)
                st.setdefault("close_pending", {}).pop(f"{addr}:{c}", None)
                cl_ann[f"{addr}:{c}"] = nowms
                accum_drop(st, addr, c, t[0])
            record_events(st, addr, ev5, now)
            ft_record(st, addr, ev5, now)
            if trade:
                try:
                    trade.on_events(st, addr, tr, ev5, av, now)
                except Exception as e_:
                    print("trade.on_events:", repr(e_), file=sys.stderr)
            CLOSES_SRC["fills"] += len(ev5)
    elif blocks:
        return                                         # ارسال نشد: fts جلو نمی‌رود تا دفعه‌ی بعد دوباره امتحان شود
    for a, v in upd.items():
        fts[a] = max(v, int(fts.get(a) or 0))


# ------------------------------------------------------------------ فوروارد-تست: دنبال‌کردن کاغذی اعلان‌ها
MIDS = {"ts": 0.0, "d": {}}


def get_mids(maxage=15):
    """قیمت‌های میانی همه‌ی ارزها (یک درخواست سبک)؛ اگر قدیمی‌تر از ۲ دقیقه بود {}"""
    if time.time() - MIDS["ts"] > maxage:
        try:
            d = info({"type": "allMids"})
            if isinstance(d, dict) and d:
                MIDS["d"], MIDS["ts"] = d, time.time()
        except Exception as e:
            print("mids:", repr(e), file=sys.stderr)
    return MIDS["d"] if time.time() - MIDS["ts"] <= 120 else {}


def ft_px(coin, fallback):
    try:
        v = float(get_mids().get(coin) or 0)
    except (TypeError, ValueError):
        v = 0.0
    return v if v > 0 else (fallback or 0.0)


def ft_state(st):
    ft = st.setdefault("ft", {})
    ft.setdefault("open", {})            # "addr:coin" -> پوزیشن کاغذی باز (ورود در لحظه‌ی اعلان OPEN)
    ft.setdefault("sig", [])             # سیگنال‌های در انتظار اندازه‌گیری ۱/۴/۲۴ ساعته
    ft.setdefault("done", [])            # آخرین پوزیشن‌های کاغذی بسته‌شده
    ft.setdefault("dl", {})              # تأخیر ورود به‌ازای تریدر: addr -> [n, جمع|فاصله| bps, جمع فاصله‌ی جهت‌دار bps, تعداد نامطلوب]
    ft.setdefault("agg", {"n": 0, "w": 0, "s": 0.0, "ss": 0.0, "gp": 0.0, "gl": 0.0, "hold": 0.0})
    ft.setdefault("hz", {})              # افق → [n, برد، جمع، جمع مربع]
    ft.setdefault("tr", {})              # تریدر → [n, برد، جمع]
    ft.setdefault("since", int(time.time()))
    return ft


def ft_open(ft, addr, coin, szi, px, now):
    if not px:
        return
    sd = 1 if szi > 0 else -1
    ft["open"][f"{addr}:{coin}"] = dict(ts=int(now), px=px, sd=sd)
    ft["sig"].append(dict(ts=int(now), a=addr, c=coin, sd=sd, px=px, r={}))
    del ft["sig"][:-400]
    if len(ft["open"]) > 400:
        for k in sorted(ft["open"], key=lambda x: ft["open"][x]["ts"])[:len(ft["open"]) - 400]:
            ft["open"].pop(k, None)


def ft_close(ft, addr, coin, px, now):
    o = ft["open"].pop(f"{addr}:{coin}", None)
    if not o or not px or not o["px"]:
        return
    ret = o["sd"] * (px / o["px"] - 1) - FT_COST
    ag = ft["agg"]
    ag["n"] += 1
    ag["w"] += 1 if ret > 0 else 0
    ag["s"] += ret
    ag["ss"] += ret * ret
    ag["gp"] += max(ret, 0.0)
    ag["gl"] += max(-ret, 0.0)
    ag["hold"] += now - o["ts"]
    tr = ft["tr"].setdefault(addr, [0, 0, 0.0])
    tr[0] += 1
    tr[1] += 1 if ret > 0 else 0
    tr[2] += ret
    ft["done"].append([int(now), addr, coin, o["sd"], round(100 * ret, 3), int(now - o["ts"])])
    del ft["done"][:-3000]


def ft_delay(ft, addr, coin, n):
    """تأخیر ورود: فاصله‌ی قیمت ورود خود تریدر (entryPx) تا قیمت میانی لحظه‌ی اعلان ما، برحسب bps.
    ‹مطلق› = اندازه‌ی فاصله؛ ‹جهت‌دار› = مثبت یعنی قیمت بعد از ورود تریدر در جهت معامله رفته و کپی‌کننده گران‌تر وارد می‌شود (نامطلوب)،
    منفی یعنی به نفع کپی‌کننده. فقط با قیمت میانیِ واقعی ثبت می‌شود (نه جایگزین mark)."""
    try:
        entry = float(n.get("entry") or 0)
        mid = float((get_mids().get(coin)) or 0)
        sd = 1 if n["szi"] > 0 else -1
    except (TypeError, ValueError, KeyError):
        return
    if entry <= 0 or mid <= 0:
        return
    adv = max(-FT_DELAY_CLIP, min(FT_DELAY_CLIP, sd * (mid / entry - 1) * 1e4))
    z = ft["dl"].setdefault(addr, [0, 0.0, 0.0, 0])
    z[0] += 1
    z[1] += abs(adv)
    z[2] += adv
    z[3] += 1 if adv > 0 else 0


def ft_record(st, addr, ev5, now):
    """هر رویداد اعلام‌شده را کاغذی دنبال می‌کند: OPEN/FLIP = ورود در قیمت میانی لحظه‌ی اعلان؛ CLOSE/FLIP = خروج.
    (ADD/REDUCE نادیده گرفته می‌شود تا نتیجه ساده و قابل‌فهم بماند.) هیچ‌وقت جریان اصلی را خراب نمی‌کند."""
    if not FT_ON:
        return
    try:
        ft = ft_state(st)
        for e in ev5:
            k, coin, n, o = e[0], e[1], e[2], e[3]
            t = e[4] if len(e) > 4 else None
            if k == "OPEN":
                ft_open(ft, addr, coin, n["szi"], ft_px(coin, mark_of(n)), now)
                ft_delay(ft, addr, coin, n)
            elif k == "FLIP":
                ft_close(ft, addr, coin, ft_px(coin, mark_of(n)), now)
                ft_open(ft, addr, coin, n["szi"], ft_px(coin, mark_of(n)), now)
                ft_delay(ft, addr, coin, n)
            elif k == "CLOSE":
                ex = (t[2] or {}).get("exit") if (t and len(t) > 2 and t[2]) else None
                ft_close(ft, addr, coin, ft_px(coin, ex or mark_of(o)), now)
    except Exception as ex_:
        print("ft_record:", repr(ex_), file=sys.stderr)


def ft_update(st, now):
    """هر FT_EVERY ثانیه: بازده ۱/۴/۲۴ ساعته‌ی سیگنال‌های باز را اندازه می‌گیرد و پوزیشن‌های کاغذیِ خیلی قدیمی را می‌بندد"""
    if not FT_ON or now - st.get("ft_run", 0) < FT_EVERY:
        return
    st["ft_run"] = now
    ft = ft_state(st)
    if not ft["sig"] and not ft["open"]:
        return
    mids = get_mids(0)
    if not mids:
        return
    keep = []
    for sg in ft["sig"]:
        p = 0.0
        try:
            p = float(mids.get(sg["c"]) or 0)
        except (TypeError, ValueError):
            pass
        for h in FT_HOURS:
            key = str(h)
            if key in sg["r"] or now - sg["ts"] < h * 3600:
                continue
            if now - sg["ts"] > h * 3600 + FT_LATE or p <= 0:      # دیرِ اندازه‌گیری (مثلاً ربات خاموش بود) = داده‌ی مغرضانه؛ ثبت نمی‌شود
                sg["r"][key] = None
            else:
                v = sg["r"][key] = sg["sd"] * (p / sg["px"] - 1) - FT_COST
                z = ft["hz"].setdefault(key, [0, 0, 0.0, 0.0])      # هر افق به‌محض اندازه‌گیری شمرده می‌شود
                z[0] += 1
                z[1] += 1 if v > 0 else 0
                z[2] += v
                z[3] += v * v
        if not all(str(h) in sg["r"] for h in FT_HOURS):
            keep.append(sg)
    ft["sig"] = keep
    for key, o in list(ft["open"].items()):
        if now - o["ts"] > FT_MAX_HOLD_D * 86400:
            a, coin = key.split(":", 1)
            try:
                px = float(mids.get(coin) or 0)
            except (TypeError, ValueError):
                px = 0.0
            if px > 0:
                ft_close(ft, a, coin, px, now)
            else:
                ft["open"].pop(key, None)


def _mean_t(n, s, ss):
    """میانگین و آماره‌ی t (میانگین ÷ خطای معیار)؛ t فقط از ۲ نمونه به بالا"""
    if n < 1:
        return 0.0, None
    m = s / n
    if n < 2:
        return m, None
    se = math.sqrt(max(ss / n - m * m, 0.0) * n / (n - 1) / n)
    return m, (m / se if se > 0 else None)


def ft_txt(st):
    ft = (st.get("ft") or {})
    ag = ft.get("agg") or {}
    if not FT_ON:
        return "فوروارد-تست خاموش است (FWD_TEST=1 برای روشن‌کردن)."
    days = (time.time() - ft.get("since", time.time())) / 86400
    lines = ["📐 <b>فوروارد-تست: اگر اعلان‌ها را دنبال می‌کردی چه می‌شد؟</b>",
             f"از {days:.1f} روز پیش ثبت می‌شود. فرض: ورود و خروج با قیمت میانی لحظه‌ی اعلان، هزینه‌ی رفت‌وبرگشت {FT_COST * 1e4:.0f} نقطه‌ی پایه، بدون اهرم، هر سیگنال یک واحد برابر.", ""]
    n = ag.get("n", 0)
    if n:
        m, t = _mean_t(n, ag["s"], ag["ss"])
        pf = ag["gp"] / ag["gl"] if ag.get("gl", 0) > 0 else None
        lines.append(f"<b>پوزیشن‌های کاغذیِ بسته‌شده (ورود تا خروج تریدر):</b> {n} · ✅ {100 * ag['w'] / n:.0f}٪ سودده · میانگین خالص {100 * m:+.2f}٪ هر پوزیشن"
                     + (f" · PF {pf:.2f}" if pf else "") + (f" · t={t:.1f}" if t is not None else "") + f" · میانگین نگهداری {dur_txt(ag['hold'] / n)}")
    else:
        lines.append("هنوز پوزیشن کاغذیِ بسته‌شده‌ای ثبت نشده.")
    rows = []
    for h in FT_HOURS:
        z = (ft.get("hz") or {}).get(str(h))
        if z and z[0]:
            m, t = _mean_t(z[0], z[2], z[3])
            rows.append(f"  بعد از {h} ساعت: {z[0]} سیگنال · ✅ {100 * z[1] / z[0]:.0f}٪ · میانگین خالص {100 * m:+.2f}٪" + (f" · t={t:.1f}" if t is not None else ""))
    if rows:
        lines += ["", "<b>بازده ثابت‌افق بعد از هر ورود (OPEN/FLIP):</b>"] + rows
    # Rolling 30/60/90-day forward-test from closed paper trades only.
    now_ts = int(time.time())
    for days in FT_WINDOWS_DAYS:
        cutoff = now_ts - days * 86400
        sample = [x for x in ft.get("done", []) if int(x[0]) >= cutoff]
        if sample:
            rets = [float(x[4]) / 100.0 for x in sample]
            mean = sum(rets) / len(rets)
            wins = sum(r > 0 for r in rets)
            # Compounded unit-equity curve; drawdown is peak-to-trough.
            eq = peak = 1.0
            mdd = 0.0
            for r in sorted(sample, key=lambda x: int(x[0])):
                eq *= max(0.0, 1.0 + float(r[4]) / 100.0)
                peak = max(peak, eq)
                if peak > 0:
                    mdd = max(mdd, (peak - eq) / peak)
            lines.append(f"📆 {days} روز اخیر: {len(sample)} پوزیشن بسته · برد {100*wins/len(sample):.0f}٪ · میانگین خالص {100*mean:+.2f}٪ · Max DD {100*mdd:.2f}٪")
        else:
            lines.append(f"📆 {days} روز اخیر: هنوز نمونه‌ی بسته‌شده‌ای ثبت نشده.")
    dl = [z for z in (ft.get("dl") or {}).values() if z and z[0]]
    if dl:
        tn = sum(z[0] for z in dl)
        ab, ad = sum(z[1] for z in dl) / tn, sum(z[2] for z in dl) / tn
        lines += ["", f"<b>⏱ تأخیر ورود</b> (entryPx تریدر تا قیمت میانی لحظه‌ی اعلان): {tn} ورود · میانگین فاصله {ab:.1f} bps · جهت‌دار {ad:+.1f} bps · {100 * sum(z[3] for z in dl) / tn:.0f}٪ نامطلوب",
                  f"  مقایسه: هزینه‌ی فرضی فوروارد {FT_COST * 1e4:.0f} bps رفت‌وبرگشت؛ تأخیر جهت‌دار بالای آن یعنی فرض هزینه خوش‌بینانه بوده."]
    trs = [(a, v) for a, v in (ft.get("tr") or {}).items() if v[0] >= 3]
    if trs:
        info_t = st.get("traders") or {}
        one = lambda a, v: f"  رتبه {(info_t.get(a) or {}).get('rank', '—')} <code>{short(a)}</code> · {v[0]} بسته · ✅ {100 * v[1] / v[0]:.0f}٪ · میانگین {100 * v[2] / v[0]:+.2f}٪"
        trs.sort(key=lambda x: -x[1][2] / x[1][0])
        lines += ["", "🏆 <b>بهترین‌ها برای دنبال‌کننده</b> (حداقل ۳ پوزیشن)"] + [one(a, v) for a, v in trs[:3]]
        worst = [x for x in reversed(trs) if x[1][2] < 0][:3]
        if worst:
            lines += ["⚠️ <b>ضعیف‌ترین‌ها</b>"] + [one(a, v) for a, v in worst]
    lines.append("")
    if n < 30:
        lines.append("⚠️ نمونه هنوز کمتر از ۳۰ پوزیشن است؛ از این اعداد نتیجه نگیر. فقط وقتی t بالاتر از حدود ۲ و نمونه بزرگ باشد، سود احتمالاً واقعی است.")
    elif ag["s"] <= 0:
        lines.append("با این هزینه‌ها تا الان دنبال‌کردن اعلان‌ها سودده نبوده است.")
    return "\n".join(lines)


# ------------------------------------------------------------------ بررسی دوباره‌ی سلامت تریدرهای فعلی (بین بازسازی‌های ۱۲ ساعته)
RECHECK = {"running": False, "result": None}


def _recheck_worker(addrs):
    _ctx.rebuild = True
    try:
        RECHECK["result"] = recheck_traders(addrs)
    except Exception as e:
        print("recheck error:", repr(e), file=sys.stderr)
    finally:
        RECHECK["running"] = False


def has_announced(st, a):
    return any(v.get("ann", v.get("value", 0) >= MIN_NOTIONAL) for v in ((st.get("pos") or {}).get(a) or {}).values())


def apply_recheck(st, res):
    """سنجه‌های تازه را روی تریدرها می‌نویسد؛ تریدری که RECHECK_STRIKES بار پیاپی رد شد از فهرست خارج می‌شود
    (اگر پوزیشن اعلام‌شده دارد فقط تا بستنش دنبال می‌شود). تریدرهای دستی دست‌نخورده می‌مانند.
    محافظ: اگر یک‌جا بیش از RECHECK_MAX_FRAC فهرست فعال رد شود، حذف انجام نمی‌شود (احتمال داده‌ی ناقص API)."""
    lines, cand, active = [], [], 0
    for a, r in res.items():
        t = (st.get("traders") or {}).get(a)
        if not t or t.get("dropped") or t.get("pnl") is None:
            continue
        active += 1
        t.update(pnl=r["pnl"], roi=r["roi"], pnl_s=r["pnl_s"], cur_dd=r["cur_dd"], flow_pct=r["flow_pct"], coarse=r["coarse"])
        t["mdd"] = max(r["mdd"], t.get("mdd_f") or 0)
        why = demote_reasons(r, t)
        t["bad"] = t.get("bad", 0) + 1 if why else 0
        if not why or t["bad"] < RECHECK_STRIKES:
            continue
        cand.append((a, t, why))
    if RECHECK_MAX_FRAC > 0 and len(cand) >= 3 and len(cand) > RECHECK_MAX_FRAC * active:
        for a, t, why in cand:
            t["bad"] = RECHECK_STRIKES - 1                  # حذف نشد؛ در بررسی بعدی دوباره سنجیده می‌شود
        now = time.time()
        if now - st.get("mass_warn", 0) > 6 * 3600:
            st["mass_warn"] = now
            ex = "؛ ".join(cand[0][2])
            send(f"⚠️ <b>بررسی سلامت {len(cand)} از {active} تریدر فعال را یک‌جا رد کرد؛ حذف انجام نشد</b>\n"
                 f"این معمولاً یعنی داده‌ی ناقص از API، نه افت واقعی همه. نمونه‌ی دلیل: {html.escape(ex)}\n"
                 f"اگر واقعی است، با /ban یا کم‌کردن فهرست دستی اقدام کن؛ محافظ با RECHECK_MAX_FRAC تنظیم می‌شود.")
        print(f"recheck: mass demotion blocked ({len(cand)}/{active})", file=sys.stderr)
        return
    for a, t, why in cand:
        held = has_announced(st, a)
        if held:
            t["dropped"] = True
        else:
            for key in ("traders", "pos", "seen"):
                (st.get(key) or {}).pop(a, None)
            LIVE.pop(a, None)
        lines.append(f"• رتبه {t.get('rank', '—')} <code>{short(a)}</code>: " + "؛ ".join(why)
                     + (" — پوزیشن باز دارد؛ فقط تا بستنش دنبال می‌شود" if held else ""))
    if lines:
        send("🔻 <b>خروج تریدر از فهرست (بررسی دوباره‌ی سلامت)</b>\n" + "\n".join(lines)
             + f"\nشرط: {RECHECK_STRIKES} بررسی پیاپی ناموفق. اگر دوباره شرایط را پیدا کند، در بازسازی بعدی فهرست برمی‌گردد.")


# ------------------------------------------------------------------ قابلیت‌های جدید: لیکوئید، آمار، خلاصه‌ی روزانه، /top
KIND_FA = {"OPEN": "باز کردن", "CLOSE": "بستن", "FLIP": "معکوس", "ADD": "افزایش", "REDUCE": "کاهش"}


def liq_scan(fetched, now, last):
    """قابلیت ۱: پوزیشن‌های بزرگی که قیمت فعلی‌شان نزدیک قیمت تصفیه است"""
    out = []
    for addr, ps in fetched.items():
        for coin, p in ps.items():
            if not p.get("liq") or p["value"] < LIQ_MIN_USD:
                continue
            mk = mark_of(p)
            if not mk:
                continue
            is_long = p["szi"] > 0
            if (is_long and p["liq"] >= mk) or (not is_long and p["liq"] <= mk):   # سمت تصفیه نامعتبر (مثلاً داده‌ی ناقص)
                continue
            dist = abs(mk - p["liq"]) / mk * 100
            if dist <= LIQ_PCT and now - last.get(f"{addr}:{coin}", 0) >= LIQ_COOLDOWN:
                out.append(dict(addr=addr, coin=coin, p=p, mk=mk, dist=dist))
    return sorted(out, key=lambda x: x["dist"])[:8]


def fmt_liq(items, st):
    lines = [f"⚠️ <b>پوزیشن بزرگ نزدیک قیمت تصفیه (لیکوئید)</b> — فاصله ≤ {LIQ_PCT:g}٪"]
    for it in items:
        p, t = it["p"], (st.get("traders") or {}).get(it["addr"], {})
        forced = "فروش" if p["szi"] > 0 else "خرید"
        lines.append(f"\n{'🟢' if p['szi'] > 0 else '🔴'} <b>{side(p['szi'])} {html.escape(it['coin'])}</b> · {money(p['value'])} · تریدر رتبه {t.get('rank', '—')} <code>{short(it['addr'])}</code>\n"
                     f"   قیمت فعلی {px(it['mk'])} · قیمت تصفیه {px(p['liq'])} → فقط {it['dist']:.1f}٪ فاصله\n"
                     f"   اگر تصفیه شود، «{forced} اجباری» با حجم بزرگ می‌تواند قیمت را تند حرکت دهد.")
    return "\n".join(lines)


def record_events(st, addr, ev5, now):
    """قابلیت‌های ۳ و ۷: ثبت رویدادها (۲۴ ساعت اخیر) و نتیجه‌ی بستن‌ها؛ حذف خودکار تریدر بدعمل‌کرد (اختیاری)"""
    log = st.setdefault("evlog", [])
    for e in ev5:
        k, coin, n, o, t = e[0], e[1], e[2], e[3], e[4]
        cur = o if k == "CLOSE" else n
        log.append([int(now), addr, k, coin, 1 if cur["szi"] > 0 else -1, round(cur["value"])])
        stats = t[2] if len(t) > 2 else None
        if k == "CLOSE" and stats:
            pf = st.setdefault("perf", {}).setdefault(addr, {"n": 0, "w": 0, "pnl": 0.0, "pct": 0.0})
            pf["n"] += 1
            pf["w"] += 1 if stats["pnl"] > 0 else 0
            pf["pnl"] += stats["pnl"]
            pf["pct"] += 100 * stats["pnl"] / cur["value"] if cur["value"] else 0
            cl = st.setdefault("closes", [])
            cl.append([int(now), addr, coin, 1 if cur["szi"] > 0 else -1, round(stats["pnl"]), round(cur["value"])])
            del cl[:-200]
            if (AUTO_BAN_MIN > 0 and pf["n"] >= AUTO_BAN_MIN and pf["pnl"] < 0 and pf["w"] / pf["n"] < AUTO_BAN_WR
                    and addr not in st.get("banned", [])):
                PENDING.append(("ban", addr))
                apply_pending(st)
                send(f"🚫 <b>حذف خودکار تریدر</b> <code>{short(addr)}</code> (رتبه {(st.get('traders') or {}).get(addr, {}).get('rank', '—')})\n"
                     f"از {pf['n']} پوزیشن بسته‌شده‌ی ثبت‌شده فقط {100 * pf['w'] / pf['n']:.0f}٪ سودده بوده و جمع نتیجه‌اش {smoney(pf['pnl'])} است.\n"
                     f"برگرداندن: <code>/unban {addr}</code>")
    cut = now - LOG_KEEP_S
    st["evlog"] = [x for x in log if x[0] >= cut][-500:]


def stats_txt(st):
    """قابلیت ۳: آمار نتیجه‌ی پوزیشن‌های بسته‌شده‌ی تریدرها از زمان شروع ثبت"""
    perf = dict(st.get("perf") or {})
    n = sum(p["n"] for p in perf.values())
    if not n:
        return "هنوز نتیجه‌ی بسته‌شده‌ای ثبت نشده؛ با بسته‌شدن پوزیشن‌ها آمار ساخته می‌شود."
    w = sum(p["w"] for p in perf.values())
    pnl = sum(p["pnl"] for p in perf.values())
    pct = sum(p["pct"] for p in perf.values()) / n
    tr = st.get("traders") or {}
    lines = ["📈 <b>آمار نتیجه‌ی پوزیشن‌های بسته‌شده‌ی تریدرها</b>",
             "نتیجه‌ی خود تریدرها از زمان شروع ثبت توسط ربات (نه حساب تو)؛ سود/زیان بعد از کارمزد.", "",
             f"کل: {n} پوزیشن · ✅ {w} سودده ({100 * w / n:.0f}٪) · جمع {smoney(pnl)} · میانگین {pct:+.2f}٪ از حجم هر پوزیشن"]
    rows = [(a, p) for a, p in perf.items() if p["n"] >= 3]
    rows.sort(key=lambda x: -x[1]["pnl"])

    def one(a, p):
        return (f"  رتبه {(tr.get(a) or {}).get('rank', '—')} <code>{short(a)}</code> · {p['n']} بسته · "
                f"win {100 * p['w'] / p['n']:.0f}٪ · {smoney(p['pnl'])}")
    if rows:
        lines += ["", "🏆 <b>بهترین‌ها</b> (حداقل ۳ پوزیشن)"] + [one(a, p) for a, p in rows[:5]]
        bad = [r for r in reversed(rows) if r[1]["pnl"] < 0][:5]
        if bad:
            lines += ["", "⚠️ <b>ضعیف‌ترین‌ها</b>"] + [one(a, p) for a, p in bad]
    lines += ["", (f"حذف خودکار: روشن (حداقل {AUTO_BAN_MIN} پوزیشن، win rate زیر {AUTO_BAN_WR:.0%} و جمع منفی)" if AUTO_BAN_MIN > 0
                   else "حذف خودکار: خاموش (برای روشن‌کردن: AUTO_BAN_MIN_CLOSES=8 در Render)")]
    return "\n".join(lines)


def top_txt(st):
    """قابلیت ۷: پرتحرک‌ترین تریدرهای ۲۴ ساعت اخیر"""
    now = time.time()
    log = [x for x in list(st.get("evlog") or []) if x[0] >= now - LOG_KEEP_S]
    if not log:
        return "در ۲۴ ساعت اخیر رویدادی ثبت نشده (یا ثبت تازه شروع شده)."
    agg = {}
    for ts, a, k, coin, sd, usd in log:
        d = agg.setdefault(a, {"n": 0, "usd": 0, "coins": {}})
        d["n"] += 1
        d["usd"] += usd
        d["coins"][coin] = d["coins"].get(coin, 0) + usd
    tr = st.get("traders") or {}
    lines = [f"🔥 <b>پرتحرک‌ترین تریدرها (۲۴ ساعت اخیر)</b> · {len(log)} رویداد", ""]
    for i, (a, d) in enumerate(sorted(agg.items(), key=lambda x: (-x[1]["n"], -x[1]["usd"]))[:10], 1):
        coins = "، ".join(html.escape(c) for c, _ in sorted(d["coins"].items(), key=lambda x: -x[1])[:4])
        lines.append(f"{i}) رتبه {(tr.get(a) or {}).get('rank', '—')} <code>{short(a)}</code> · {d['n']} رویداد · جمع حجم {money(d['usd'])} · {coins}")
    return "\n".join(lines)


def fmt_daily(st):
    """قابلیت ۵: خلاصه‌ی روزانه"""
    now = time.time()
    tr = {a: t for a, t in (st.get("traders") or {}).items() if not t.get("dropped")}
    lines = [f"🗓 <b>خلاصه‌ی روزانه</b> · {clock(int(now * 1000))} به وقت ایران"]
    log = [x for x in list(st.get("evlog") or []) if x[0] >= now - LOG_KEEP_S]
    if log:
        cnt = {}
        for x in log:
            cnt[x[2]] = cnt.get(x[2], 0) + 1
        lines.append("رویدادهای ۲۴ ساعت اخیر: " + " · ".join(f"{v} {KIND_FA.get(k, k)}" for k, v in sorted(cnt.items(), key=lambda x: -x[1])))
    else:
        lines.append("در ۲۴ ساعت اخیر رویدادی ثبت نشده (یا ثبت تازه شروع شده).")
    cl = [x for x in list(st.get("closes") or []) if x[0] >= now - LOG_KEEP_S]
    if cl:
        wins = sum(1 for x in cl if x[4] > 0)
        lines.append(f"پوزیشن‌های بسته‌شده با نتیجه‌ی معلوم: {len(cl)} (✅ {wins} · ❌ {len(cl) - wins}) · جمع {smoney(sum(x[4] for x in cl))}")
    fag = (st.get("ft") or {}).get("agg") or {}
    if FT_ON and fag.get("n"):
        lines.append(f"📐 فوروارد-تست: {fag['n']} پوزیشن کاغذی بسته · میانگین خالص {100 * fag['s'] / fag['n']:+.2f}٪ هر پوزیشن (جزئیات: /ft)")
    agg, big = {}, []
    for a in tr:
        for c, p in (LIVE.get(a) or {}).items():
            if p["value"] < MIN_NOTIONAL:
                continue
            d = agg.setdefault(c, {"L": [0, 0.0], "S": [0, 0.0]})
            k = "L" if p["szi"] > 0 else "S"
            d[k][0] += 1
            d[k][1] += p["value"]
            big.append((p["value"], a, c, p))
    if agg:
        lines += ["", "📊 <b>وضعیت کل تریدرها روی هر ارز</b> (بیشترین حجم)"]
        for c, d in sorted(agg.items(), key=lambda x: -(x[1]["L"][1] + x[1]["S"][1]))[:8]:
            lines.append(f"{html.escape(c)}: 🟢 {d['L'][0]} تریدر {money(d['L'][1])} · 🔴 {d['S'][0]} تریدر {money(d['S'][1])}")
        lines += ["", "🏔 <b>بزرگ‌ترین پوزیشن‌های باز</b>"]
        for v, a, c, p in sorted(big, key=lambda x: -x[0])[:3]:
            lines.append(f"{'🟢' if p['szi'] > 0 else '🔴'} {side(p['szi'])} {html.escape(c)} · {money(v)} · رتبه {tr[a].get('rank', '—')} · ورود {px(p['entry'])} · فعلی {px(mark_of(p))}")
    return "\n".join(lines)


def hourly_stats(st):
    """جمع لانگ/شورت HOURLY_TOP تریدر برتر از آخرین پوزیشن‌های خوانده‌شده (بدون درخواست اضافی به API).
    وزن تریدر خطی از HOURLY_RANK_W (رتبه‌ی ۱) تا ۱ (آخرین)؛ پوزیشن‌های کوچک‌تر از HOURLY_MIN_USD حساب نمی‌شوند.
    L/S = دلار خام؛ wL/wS = دلار وزن‌دار با سقف سهم هر تریدر (HOURLY_CAP_PCT). ew = میانگین سهم لانگ تریدرها (هر نفر یک رأی)."""
    tr = [(a, t) for a, t in (st.get("traders") or {}).items() if not t.get("dropped")]
    tr.sort(key=lambda x: x[1].get("rank") if isinstance(x[1].get("rank"), int) else 999)
    tr = tr[:HOURLY_TOP]
    floor = MIN_NOTIONAL if HOURLY_MIN_USD < 0 else HOURLY_MIN_USD
    rows = []                                            # (وزن رتبه، لانگ، شورت، پوزیشن‌های بالای آستانه)
    seen = 0
    for i, (a, t) in enumerate(tr):
        ps = LIVE.get(a)
        if ps is None:
            continue
        seen += 1
        w = 1.0 + (HOURLY_RANK_W - 1.0) * (len(tr) - 1 - i) / max(len(tr) - 1, 1)
        big = {c: p for c, p in ps.items() if p["value"] >= floor}
        lv = sum(p["value"] for p in big.values() if p["szi"] > 0)
        sv = sum(p["value"] for p in big.values() if p["szi"] <= 0)
        rows.append((w, lv, sv, big, a))
    scale = [1.0] * len(rows)                            # سقف سهم: تریدر بزرگ‌تر از CAP٪ کل، تکرارشونده کوچک می‌شود
    if HOURLY_CAP_PCT > 0 and len(rows) * HOURLY_CAP_PCT >= 100:
        cap = HOURLY_CAP_PCT / 100
        for _ in range(8):
            m = [r[0] * (r[1] + r[2]) * f for r, f in zip(rows, scale)]
            tot_m = sum(m)
            if tot_m <= 0:
                break
            changed = False
            for j, v in enumerate(m):
                if v > cap * tot_m * 1.001:
                    scale[j] *= cap * tot_m / v
                    changed = True
            if not changed:
                break
    L = S = wL = wS = 0.0
    nl = ns = nf = 0
    coins = {}
    ew = []
    top_share = 0.0
    trader_amounts = []
    whale_l = whale_s = 0.0
    tot_raw = sum(r[1] + r[2] for r in rows)
    for (w, lv, sv, big, a), f in zip(rows, scale):
        for c, p in big.items():
            d = coins.setdefault(c, {"L": [0, 0.0, 0.0], "S": [0, 0.0, 0.0]})
            k = "L" if p["szi"] > 0 else "S"
            d[k][0] += 1
            d[k][1] += p["value"]
            d[k][2] += p["value"] * w * f
        L, S, wL, wS = L + lv, S + sv, wL + lv * w * f, wS + sv * w * f
        trader_amounts.append((lv + sv, lv, sv))

        if lv == 0 and sv == 0:
            nf += 1
        else:
            ew.append(lv / (lv + sv))
            if lv >= sv:
                nl += 1
            else:
                ns += 1
        if tot_raw > 0:
            top_share = max(top_share, (lv + sv) / tot_raw)
    # Whale Bias: جهت سه تریدر با بزرگ‌ترین ارزش پوزیشن؛ مستقل از وزن رتبه
    for _, lv, sv in sorted(trader_amounts, reverse=True)[:3]:
        whale_l += lv
        whale_s += sv
    total_by_trader = [x[0] for x in trader_amounts if x[0] > 0]
    hhi = sum((v / sum(total_by_trader)) ** 2 for v in total_by_trader) if total_by_trader else 0.0
    return dict(n=len(tr), seen=seen, L=L, S=S, wL=wL, wS=wS, nl=nl, ns=ns, nf=nf, coins=coins, floor=floor,
                ew=(100 * sum(ew) / len(ew)) if ew else None, top_share=100 * top_share,
                hhi=hhi, effective_n=(1 / hhi) if hhi else 0,
                whale_share=(100 * whale_l / (whale_l + whale_s)) if whale_l + whale_s else None,
                trader_amounts=trader_amounts,
                capped=any(f < 0.999 for f in scale))



def hourly_position_change(st, h, update_prev=True):
    """مقایسه‌ی پوزیشن‌های فعلی با snapshot گزارش قبلی؛ فقط داده‌های LIVE، بدون API اضافه."""
    current = {}
    traders = {a: t for a, t in (st.get("traders") or {}).items() if not t.get("dropped")}
    for a, t in traders.items():
        for coin, p in (LIVE.get(a) or {}).items():
            if p.get("value", 0) < h["floor"]:
                continue
            signed = float(p.get("value", 0)) * (1 if p.get("szi", 0) > 0 else -1)
            current[f"{a}:{coin}"] = {"v": signed, "coin": coin, "rank": t.get("rank", "—")}
    previous = st.get("hr_pos") or {}
    opened = closed = increased = reduced = flipped = 0
    up_usd = down_usd = net_delta = 0.0
    for key in set(current) | set(previous):
        cur = current.get(key)
        prev = previous.get(key)
        cv = float(cur["v"]) if cur else 0.0
        pv = float(prev.get("v", 0)) if prev else 0.0
        if prev is None and cur is not None:
            opened += 1
            up_usd += abs(cv)
            net_delta += cv
        elif cur is None and prev is not None:
            closed += 1
            down_usd += abs(pv)
            net_delta -= pv
        elif pv * cv < 0:
            flipped += 1
            down_usd += abs(pv)
            up_usd += abs(cv)
            net_delta += cv - pv
        elif abs(cv) > abs(pv):
            increased += 1
            up_usd += abs(cv) - abs(pv)
            net_delta += cv - pv
        elif abs(cv) < abs(pv):
            reduced += 1
            down_usd += abs(pv) - abs(cv)
            net_delta += cv - pv
    if update_prev:
        st["hr_pos"] = current
    return {"opened": opened, "closed": closed, "increased": increased, "reduced": reduced,
            "flipped": flipped, "up_usd": up_usd, "down_usd": down_usd,
            "net_delta": net_delta, "has_previous": bool(previous)}

def mood_of(share):
    hi, lo = HOURLY_BIAS, 100 - HOURLY_BIAS
    return "🟢 غلبه‌ی لانگ" if share >= hi else ("🔴 غلبه‌ی شورت" if share <= lo else "⚪️ متعادل")


def fmt_hourly(st, update_prev=True):
    h = hourly_stats(st)
    lines = [f"🕐 <b>گزارش روند بازار</b> · {clock(int(time.time() * 1000))} به وقت ایران",
             f"بر اساس {h['seen']} تریدر از {h['n']} تریدر برتر فهرست · پوزیشن ≥ {money(h['floor'])}"
             + (f" · وزن رتبه‌ی ۱ = {HOURLY_RANK_W:g}×" if HOURLY_RANK_W > 1 else "")]
    tot, wtot = h["L"] + h["S"], h["wL"] + h["wS"]
    if not h["seen"] or tot <= 0 or wtot <= 0:
        lines.append("هنوز پوزیشن بازی (بالای آستانه) ثبت نشده یا داده‌ی کافی نیست.")
        return "\n".join(lines)
    if h["seen"] < HOURLY_MIN_N:
        lines += ["", f"⚠️ <b>نمونه کوچک است</b>: فقط {h['seen']} تریدر داخل فهرست (کمتر از {HOURLY_MIN_N}). جهت‌گیری بازار نشان داده نمی‌شود؛ فهرست را بررسی کن (/traders ، /status).",
                  f"🟢 لانگ {money(h['L'])} · 🔴 شورت {money(h['S'])}"]
        pos = []                                         # نمونه کوچک: به‌جای جهت‌گیری، خود پوزیشن‌ها را نشان بده
        for a, t in (st.get("traders") or {}).items():
            if t.get("dropped"):
                continue
            for c, p in (LIVE.get(a) or {}).items():
                if p["value"] >= h["floor"]:
                    pos.append((p["value"], t.get("rank", "—"), c, p))
        if pos:
            lines += ["", "📌 <b>پوزیشن‌های باز</b>"]
            for v, rk, c, p in sorted(pos, key=lambda x: -x[0])[:8]:
                lines.append(f"{'🟢' if p['szi'] > 0 else '🔴'} {side(p['szi'])} {html.escape(c)} · {money(v)} · رتبه {rk} · ورود {px(p['entry'])} · فعلی {px(mark_of(p))}")
        return "\n".join(lines)
    share = 100 * h["wL"] / wtot
    raw = 100 * h["L"] / tot
    lines += ["", f"{mood_of(share)}: سهم لانگ {share:.0f}٪ · شورت {100 - share:.0f}٪"
              + (f" (وزن‌دار؛ بدون وزن {raw:.0f}٪)" if HOURLY_RANK_W > 1 else ""),
              f"🟢 لانگ {money(h['L'])} · 🔴 شورت {money(h['S'])} (جمع {money(tot)})",
              f"تریدرها: {h['nl']} غالباً لانگ · {h['ns']} غالباً شورت · {h['nf']} بدون پوزیشن"]
    if h["ew"] is not None:
        lines.append(f"🗳 هر تریدر یک رأی: میانگین سهم لانگ {h['ew']:.0f}٪")
    if h["top_share"] >= 50:
        lines.append(f"⚠️ تمرکز: یک تریدر به‌تنهایی {h['top_share']:.0f}٪ از کل دلار پوزیشن‌هاست"
                     + (f" (در سهم بالا به سقف {HOURLY_CAP_PCT:g}٪ کاهش یافته)" if h["capped"] else ""))
    # چهار شاخص مستقل؛ وزن‌دهی و رأی تریدرها عمداً از هم جدا نگه داشته می‌شوند.
    if h.get("whale_share") is not None:
        lines += ["", "🧭 <b>چهار شاخص مستقل بازار</b>",
                  f"🐋 Whale Bias (سه تریدر بزرگ‌تر): لانگ {h['whale_share']:.0f}٪ · شورت {100-h['whale_share']:.0f}٪"]
    if h.get("ew") is not None:
        consensus = "تمایل به لانگ" if h["ew"] >= 55 else ("تمایل به شورت" if h["ew"] <= 45 else "بدون اجماع")
        lines.append(f"🗳 Trader Consensus: میانگین رأی برابر {h['ew']:.0f}٪ لانگ · {consensus} ({h['nl']} لانگ‌غالب / {h['ns']} شورت‌غالب)")
    if tot > 0:
        lines.append(f"🏦 Capital Concentration: سهم بزرگ‌ترین تریدر {h['top_share']:.0f}٪ · HHI {h['hhi']:.3f} · تعداد مؤثر تریدرها {h['effective_n']:.1f}")
    pc = hourly_position_change(st, h, update_prev=update_prev)
    if pc["has_previous"]:
        lines.append(f"🔄 Position Change: {pc['opened']} بازشدن · {pc['closed']} بسته‌شدن · {pc['increased']} افزایش · {pc['reduced']} کاهش · {pc['flipped']} تغییر جهت")
        lines.append(f"   تغییر خالص مواجهه: {'+' if pc['net_delta'] >= 0 else '−'}{money(abs(pc['net_delta']))} · افزایش {money(pc['up_usd'])} / کاهش و خروج {money(pc['down_usd'])}")
    else:
        lines.append("🔄 Position Change: در گزارش بعدی، تغییرات نسبت به این snapshot محاسبه می‌شود (هنوز مبنای قبلی وجود ندارد).")
    now = time.time()
    hist = [x for x in (st.get("hr_hist") or []) if now - x[0] < 12 * 3600]
    if hist:
        lines.append(f"تغییر نسبت به گزارش قبلی ({clock(int(hist[-1][0] * 1000))}): {share - hist[-1][1]:+.1f} درصدواحد")
        if len(hist) >= 2:
            seq = [x[1] for x in hist[-(HOURLY_HIST - 1):]] + [share]
            span = (now - hist[-(HOURLY_HIST - 1):][0][0]) / 3600
            lines.append(f"روند {span:.0f} ساعت اخیر (سهم لانگ): " + " ← ".join(f"{v:.0f}٪" for v in seq))
    if update_prev:
        st["hr_hist"] = (hist + [[now, round(share, 2)]])[-HOURLY_HIST:]
    big = sorted(h["coins"].items(), key=lambda x: -(x[1]["L"][1] + x[1]["S"][1]))[:8]
    if big:
        lines += ["", "📊 <b>ارزهای پرحجم</b>"]
        for c, d in big:
            wt = d["L"][2] + d["S"][2]
            lines.append(f"{html.escape(c)}: 🟢 {d['L'][0]} تریدر {money(d['L'][1])} · 🔴 {d['S'][0]} تریدر {money(d['S'][1])} · لانگ {100 * d['L'][2] / wt:.0f}٪")
    return "\n".join(lines)


# ------------------------------------------------------------------ دستورهای تلگرام + سلامت سرویس
LIVE = {}            # آخرین پوزیشن‌های خوانده‌شده (فقط حافظه؛ برای /pos)
INFO = {"last_scan": 0, "events": 0, "fails": 0, "scans": 0}


def handle_command(text, st):
    cmd = text.split()[0].split("@")[0].lower()
    tr = {a: t for a, t in (st.get("traders") or {}).items() if not t.get("dropped")}
    if cmd in ("/start", "/help"):
        return ("🤖 <b>ردیاب تریدرهای پرسود Hyperliquid</b>\n/traders — فهرست تریدرهای دنبال‌شده\n"
                "/pos — پوزیشن‌های بازِ آن‌ها (آخرین بررسی)\n/top — پرتحرک‌ترین تریدرهای ۲۴ ساعت اخیر\n/stats — آمار نتیجه‌ی پوزیشن‌های بسته‌شده\n/ft — فوروارد-تست: نتیجه‌ی دنبال‌کردن کاغذی اعلان‌ها\n/daily — خلاصه‌ی روزانه (همین الان)\n/hourly — روند لانگ/شورت تریدرهای برتر (همین الان)\n/status — وضعیت ربات\n/verified — حساب‌های تأییدشده‌ی تاریخچه (≥۵ روز) · /hist — رده‌بندی پایداری\n/rebuild — ساخت فوری فهرست تریدرها\n/gistcheck — بررسی پشتیبان Gist (توکن و آیدی)\n/mode — حالت اعلان (all / quiet / closes)\n/ban · /unban · /add · /banned — مدیریت آدرس‌ها\n/trade [on|off] — معامله‌ی خودکار (وضعیت / روشن / خاموش)\n/panic — بستن همه‌ی پوزیشن‌ها (با /panic confirm) و خاموش کردن معامله\n/id — شناسه‌ی این چت")
    if cmd in ("/ban", "/unban", "/add", "/banned"):
        return admin_cmd(cmd, text, st)
    if cmd in ("/trade", "/panic"):
        return trade.command(text, st) if trade else "ماژول معامله بارگذاری نشده (trade.py را کنار main.py بگذار)."
    if cmd == "/mode":
        parts = text.split()
        arg = parts[1].lower() if len(parts) > 1 else ""
        if arg in MODES:
            st["mode"] = arg
            return f"✅ حالت اعلان: <b>{arg}</b> — {MODES[arg]}"
        return ("حالت فعلی: <b>" + mode_now(st) + "</b> — " + MODES[mode_now(st)] + "\n"
                + "\n".join(f"/mode {k} — {v}" for k, v in MODES.items()))
    if cmd == "/status":
        ago = f"{(time.time() - INFO['last_scan']) / 60:.0f} دقیقه پیش" if INFO["last_scan"] else "هنوز نه"
        lb = f"{(time.time() - st.get('lb_ts', 0)) / 3600:.1f} ساعت پیش" if st.get("lb_ts") else "—"
        return (f"✅ ربات فعال است · نسخه {VERSION}\n"
                f"تنظیمات: رتبه‌بندی {RANK_MODE} · حداقل تریدر {MIN_TOP} · ROI_CROSSCHECK {ROI_CROSSCHECK} · POS_CORR_MAX {POS_CORR_MAX:g} · "
                f"MAX_ROI {MAX_ROI:g} · MIN_SMOOTH {MIN_SMOOTH:g} · WEEK_GREEN {WEEK_GREEN}\n"
                f"تعداد تریدر: {len(tr)} · تعداد بررسی‌ها: {INFO['scans']} · آخرین بررسی: {ago}\n"
                f"آخرین به‌روزرسانی فهرست تریدرها: {lb}" + (f" · بازسازی در حال انجام ({(time.time() - REBUILD['started']) / 60:.0f} دقیقه)" if REBUILD["running"] else "") + f"\nحالت اعلان: {mode_now(st)} · جریان هم‌زمان: {'روشن' if FLOW_ON else 'خاموش'} · هشدار تصفیه: {'روشن' if LIQ_ON else 'خاموش'} · پشتیبان state: {backup_txt()}\nاعلان‌های ارسال‌شده: {INFO['events']} · خطای آخرین بررسی: {INFO['fails']}\n" +
                (html.escape(REBUILD.get("last") or st.get("last_filter") or "") + ("\n" if (REBUILD.get("last") or st.get("last_filter")) else "")) + f"state این اجرا از: {INFO.get('state_src', '—')} · بستن‌های اعلام‌شده از آخرین ری‌استارت: اسنپ‌شات {CLOSES_SRC['snapshot']} · fills {CLOSES_SRC['fills']}" + (" (شبکه‌ی ایمنی fills روشن)" if FILLS_SWEEP else " (شبکه‌ی ایمنی fills خاموش)"))
    if cmd == "/rebuild":
        if REBUILD["running"]:
            return "⏳ بازسازی همین حالا در حال انجام است؛ نتیجه در /status می‌آید."
        REBUILD["force"] = True
        return "🔄 بازسازی فهرست در اسکن بعدی (کمتر از ~۱ دقیقه) شروع می‌شود و چند دقیقه طول می‌کشد. بعدش /status را بزن تا شمار حذف‌ها را ببینی."
    if cmd == "/gistcheck":
        return gist_diag()
    if cmd in ("/verified", "/hist"):
        return hist_txt("verified" if cmd == "/verified" else "")
    if cmd == "/stats":
        return stats_txt(st)
    if cmd == "/ft":
        return ft_txt(st)
    if cmd == "/top":
        return top_txt(st)
    if cmd == "/hourly":
        return fmt_hourly(st, update_prev=False) if LIVE else "هنوز اسکنی انجام نشده؛ چند دقیقه صبر کن."
    if cmd == "/daily":
        return fmt_daily(st) if LIVE else "هنوز اسکنی انجام نشده؛ چند دقیقه صبر کن."
    if cmd == "/traders":
        if not tr:
            return "هنوز فهرستی ساخته نشده."
        ordered = sorted(tr.values(), key=lambda x: x.get("rank") if isinstance(x.get("rank"), int) else 999)
        ages = sorted(a for a in (age_days(t) for t in ordered) if a is not None)
        med = f" · میانه‌ی سابقه‌ی حساب: {int(ages[len(ages) // 2]):,} روز" if ages else ""
        lines = [f"👥 <b>تریدرهای دنبال‌شده ({len(tr)} نفر)</b>",
                 f"سود و بازده {win_label()} · حداقل سابقه‌ی حساب: {MIN_HISTORY_DAYS} روز{med}", ""]
        for t in ordered:
            nm = f" «{html.escape(t['name'])}»" if t.get("name") else ""
            tag = f" ⚠️ معیار شل‌شده: {html.escape(t['relaxed'])}" if t.get("relaxed") else ""
            if t.get("roi_disputed"):
                tag += " ⚠️ ROI مورد اختلاف (TWR ضعیف، ROI ساده قبول)"
            lines.append(f"{t.get('rank', '—')}) <code>{t['addr']}</code>{nm}{tag}")
            pl = perf_line(t)
            if pl:
                lines.append(f"   {pl}{trades_txt(t)}")
            lines.append("")
        return "\n".join(lines)
    if cmd == "/pos":
        if not LIVE:
            return "هنوز اسکنی انجام نشده؛ چند دقیقه صبر کن."
        out = ["📊 <b>پوزیشن‌های باز (آخرین بررسی)</b>"]
        for a, t in tr.items():
            ps = sorted(((c, p) for c, p in (LIVE.get(a) or {}).items() if p["value"] >= MIN_NOTIONAL), key=lambda x: -x[1]["value"])
            if ps:
                out.append(f"\n<b>تریدر رتبه {t.get('rank', '—')}</b> <code>{short(a)}</code>")
                out += [f"  {'🟢' if p['szi'] > 0 else '🔴'} {side(p['szi'])} {html.escape(c)} · {money(p['value'])} · ورود {px(p['entry'])} · فعلی {px(mark_of(p))}"
                         + (f" · تصفیه {abs(mark_of(p) - p['liq']) / mark_of(p) * 100:.0f}٪ فاصله" if p.get("liq") and mark_of(p) else "") for c, p in ps[:6]]
        return "\n".join(out) if len(out) > 1 else "هیچ‌کدام پوزیشن بالای آستانه ندارند."
    return None


def poll_commands(st):
    offset = 0
    while True:
        try:
            r = post_json(f"https://api.telegram.org/bot{TOKEN}/getUpdates",
                          {"offset": offset, "timeout": 25, "allowed_updates": ["message"]}, timeout=40, tries=1)
            for u in r.get("result", []):
                offset = u["update_id"] + 1
                m = u.get("message") or {}
                chat, text = str(m.get("chat", {}).get("id", "")), (m.get("text") or "").strip()
                if not text.startswith("/"):
                    continue
                if text.split()[0].split("@")[0].lower() == "/id":
                    send(f"chat id: <code>{chat}</code>", [chat])
                elif chat in CHAT_IDS:
                    reply = handle_command(text, st)
                    if reply:
                        send(reply, [chat])
        except Exception as e:
            print("poll error:", repr(e), file=sys.stderr)
            time.sleep(8)


class _Health(BaseHTTPRequestHandler):
    def _ok(self, body=True):
        data = f"ok scans={INFO['scans']} last_scan={int(INFO['last_scan'])}".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if body:
            self.wfile.write(data)

    def do_GET(self):
        self._ok()

    def do_HEAD(self):
        self._ok(False)

    def log_message(self, *a):
        pass


def serve_health(port):
    ThreadingHTTPServer(("0.0.0.0", port), _Health).serve_forever()


def self_ping(url):
    while True:
        time.sleep(600)
        try:
            urllib.request.urlopen(url.rstrip("/") + "/health", timeout=20).read()
        except Exception as e:
            print("self-ping:", repr(e), file=sys.stderr)


# ------------------------------------------------------------------ state + run
BACKUP = {"hash": None, "last": 0.0, "busy": False, "fails": 0, "ok_ts": 0.0,
          "archive_last": 0.0, "err": ""}


def _gh(method, url, data=None, timeout=30):
    if not url.startswith("http"):
        url = GIST_API + url
    hdr = {"Accept": "application/vnd.github+json", "User-Agent": "hl-tracker", "Content-Type": "application/json"}
    if url.startswith(GIST_API):                       # توکن فقط به خود API می‌رود (نه raw_url)
        hdr["Authorization"] = f"Bearer {GIST_TOKEN}"
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, method=method, headers=hdr)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode()


def gist_fetch():
    for k in range(3):
        try:
            g = json.loads(_gh("GET", f"/gists/{GIST_ID}"))
            files = g.get("files") or {}
            # Restore archive clock from existing timestamped snapshots, avoiding an extra GET on each live-state update.
            archive_times = []
            for name in files:
                m = re.fullmatch(r"state-(\d{8}-\d{6}-\d{6})\.json", name)
                if m:
                    try:
                        archive_times.append(datetime.strptime(m.group(1), "%Y%m%d-%H%M%S-%f").replace(tzinfo=timezone.utc).timestamp())
                    except ValueError:
                        pass
            if archive_times:
                BACKUP["archive_last"] = max(archive_times)
            f = files.get(GIST_FILE)
            if not f:
                return None
            txt = f.get("content")
            if f.get("truncated") or txt is None:
                txt = _gh("GET", f["raw_url"])
            return json.loads(txt)
        except Exception as e:
            print("state restore failed:", type(e).__name__, getattr(e, "code", ""), file=sys.stderr)
            time.sleep(2 * (k + 1))
    return None


def _body(st):                                          # بدون saved_at؛ برای تشخیص «تغییر واقعی»
    return json.dumps({k: v for k, v in st.items() if k != "saved_at"}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _err_txt(e):
    """خلاصه‌ی خطا: کد HTTP + پیام GitHub (اگر بود)"""
    code = getattr(e, "code", None)
    msg = ""
    try:
        msg = json.loads(e.read().decode()).get("message", "")
    except Exception:
        pass
    hint = {401: "توکن نامعتبر/منقضی یا با فاصله و نقل‌قول اضافه چسبانده شده", 403: "توکن دسترسی gist ندارد (یا محدودیت نرخ)",
            404: "GIST_ID اشتباه است یا Gist مال اکانت دیگری است (یا توکن دسترسی ندارد)", 422: "محتوا/اسم فایل نامعتبر"}.get(code, "")
    return f"HTTP {code}: {msg}" + (f" → {hint}" if hint else "") if code else f"{type(e).__name__}: {str(e)[:100]}"


def gist_diag():
    """/gistcheck: بدون تغییر دادن چیزی، توکن و آیدی Gist را می‌آزماید و می‌گوید مشکل کجاست"""
    if not BACKUP_ON:
        return "❌ GIST_ID یا GIST_TOKEN در Render تنظیم نشده (هر دو لازم است)."
    def call(path):
        req = urllib.request.Request(GIST_API + path, headers={"Accept": "application/vnd.github+json", "User-Agent": "hl-tracker",
                                                               "Authorization": f"Bearer {GIST_TOKEN}"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, r.headers, json.loads(r.read().decode() or "null")
        except urllib.error.HTTPError as e:
            try:
                body = json.loads(e.read().decode())
            except Exception:
                body = {}
            return e.code, e.headers, body
        except Exception as e:
            return None, {}, {"message": f"{type(e).__name__}: {str(e)[:80]}"}
    out = [f"🔎 <b>بررسی پشتیبان Gist</b>", f"طول GIST_ID: {len(GIST_ID)} نویسه · توکن: {'تنظیم شده' if GIST_TOKEN else 'تنظیم نشده'}"]
    if "/" in GIST_ID or "gist.github.com" in GIST_ID or GIST_ID != GIST_ID.strip():
        out.append("⚠️ GIST_ID باید فقط رشته‌ی آخر آدرس باشد، بدون آدرس کامل و بدون فاصله.")
    if GIST_TOKEN != GIST_TOKEN.strip() or '"' in GIST_TOKEN or "'" in GIST_TOKEN:
        out.append("⚠️ در GIST_TOKEN فاصله یا نقل‌قول اضافه هست؛ پاک و دوباره بچسبان.")
    c, h, b = call("/user")
    me = None
    if c == 200:
        me = (b or {}).get("login")
        sc = h.get("X-OAuth-Scopes") if h else None
        out.append(f"✅ توکن معتبر است (اکانت: {html.escape(str(me))})")
        if sc is None:
            out.append("⚠️ توکن از نوع classic به‌نظر نمی‌رسد (fine-grained با Gist کار نمی‌کند). یک «Tokens (classic)» با تیک gist بساز.")
        elif "gist" not in [x.strip() for x in sc.split(",")]:
            out.append(f"❌ توکن دسترسی gist ندارد (دسترسی‌ها: {html.escape(sc or 'هیچ')}). توکن classic جدید با تیک gist بساز.")
        else:
            out.append("✅ دسترسی gist دارد")
    elif c == 401:
        out.append("❌ توکن نامعتبر یا منقضی است (۴۰۱). توکن classic تازه با تیک gist بساز و دوباره بچسبان.")
    else:
        out.append(f"❌ تماس با GitHub ناموفق: {c} {html.escape(str((b or {}).get('message', '')))}")
    c, h, b = call(f"/gists/{GIST_ID}")
    if c == 200:
        owner = ((b or {}).get("owner") or {}).get("login")
        files = list(((b or {}).get("files") or {}).keys())
        out.append(f"✅ Gist پیدا شد (صاحب: {html.escape(str(owner))}) · فایل‌ها: {html.escape(', '.join(files) or '—')}")
        if me and owner and owner != me:
            out.append(f"❌ این Gist مال «{html.escape(str(owner))}» است ولی توکن مال «{html.escape(str(me))}»؛ Gist را با همان اکانتِ توکن بساز.")
        if GIST_FILE not in files:
            out.append(f"⚠️ فایلی به اسم {html.escape(GIST_FILE)} در Gist نیست؛ ربات خودش می‌سازد، ولی بهتر است اسم فایل را همین بگذاری.")
    elif c == 404:
        out.append("❌ Gist با این GIST_ID پیدا نشد (۴۰۴): آیدی را از نو از آدرس Gist کپی کن، یا توکن مال اکانت دیگری است.")
    else:
        out.append(f"❌ خواندن Gist ناموفق: {c} {html.escape(str((b or {}).get('message', '')))}")
    if BACKUP["err"]:
        out.append(f"آخرین خطای آپلود: {html.escape(BACKUP['err'])}")
    return "\n".join(out)


def _upload(snapshot, h, archive_due=False):
    try:
        # The live state is refreshed on BACKUP_MIN_INTERVAL. Immutable archives are much less frequent.
        patch_files = {GIST_FILE: {"content": snapshot}}
        archive_name = None
        if archive_due:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
            archive_name = f"state-{stamp}.json"
            # Fetch the file list only when creating an archive, not on every live-state update.
            existing = json.loads(_gh("GET", f"/gists/{GIST_ID}"))
            names = sorted(
                name for name in (existing.get("files") or {})
                if name.startswith("state-") and name.endswith(".json")
            )
            # Keep the newest 20 timestamped backups.
            remove = names[:max(0, len(names) - 19)]
            patch_files[archive_name] = {"content": snapshot}
            patch_files.update({name: None for name in remove})
        _gh("PATCH", f"/gists/{GIST_ID}", {"files": patch_files})
        now = time.time()
        BACKUP.update(hash=h, fails=0, ok_ts=now)
        if archive_name:
            BACKUP["archive_last"] = now
    except Exception as e:
        BACKUP["fails"] += 1
        BACKUP["err"] = _err_txt(e)
        print("state backup failed:", type(e).__name__, getattr(e, "code", ""), BACKUP["err"], file=sys.stderr)
    finally:
        BACKUP["busy"] = False

FETCH_SUCCEEDED = False


def backup_async(st, sync=False):
    """فقط وقتی state واقعاً عوض شده و حداقل BACKUP_MIN_INTERVAL از آخرین تلاش گذشته. state بدون تریدر هرگز آپلود نمی‌شود
    (تا پشتیبان سالم با state خالیِ بعد از یک خطای شبکه رونویسی نشود)."""
    if not BACKUP_ON or not st.get("traders") or not FETCH_SUCCEEDED:
        return
    now = time.time()
    h = hashlib.sha1(_body(st).encode()).hexdigest()
    if h == BACKUP["hash"]:
        return
    sync = sync or not BG
    if not sync and (BACKUP["busy"] or now - BACKUP["last"] < BACKUP_EVERY):
        return
    archive_due = (BACKUP["archive_last"] <= 0 or now - BACKUP["archive_last"] >= BACKUP_ARCHIVE_EVERY)
    BACKUP.update(last=now, busy=True)
    snapshot = json.dumps(st, ensure_ascii=False, separators=(",", ":"))
    if sync:
        _upload(snapshot, h, archive_due)
    else:
        threading.Thread(target=_upload, args=(snapshot, h, archive_due), daemon=True).start()


def backup_txt():
    if not BACKUP_ON:
        return "خاموش"
    if not BACKUP["ok_ts"]:
        return "روشن (هنوز آپلودی نشده)" if not BACKUP["fails"] else f"روشن · {BACKUP['fails']} خطای پیاپی ({html.escape(BACKUP['err'] or '—')})"
    return f"روشن · آخرین موفق {(time.time() - BACKUP['ok_ts']) / 60:.0f} دقیقه پیش" + (f" · {BACKUP['fails']} خطا" if BACKUP["fails"] else "")


HIST_FILE = os.getenv("HIST_FILE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "history.json"))
HIST_NOTIFY = os.getenv("HIST_NOTIFY", "1") == "1"      # v77.2: بعد از هر بازسازیِ ثبت‌شده، تغییرات فهرست (ورود/حذف/تغییر رده) بی‌صدا به تلگرام می‌آید
HIST_GIST_FILE = "history.json"


def _hist_last_ts(data):
    try:
        return float(((data or {}).get("runs") or [{}])[-1].get("ts") or 0)
    except Exception:
        return 0.0


def hist_pull():
    """بعد از ری‌استارت Render (دیسک موقت): تاریخچه را از Gist برگردان، اگر از فایل محلی تازه‌تر بود"""
    if not BACKUP_ON:
        return
    try:
        import history as H
        g = json.loads(_gh("GET", f"/gists/{GIST_ID}"))
        f = (g.get("files") or {}).get(HIST_GIST_FILE)
        if not f:
            return
        txt = f.get("content")
        if f.get("truncated") or txt is None:
            txt = _gh("GET", f["raw_url"])
        remote = json.loads(txt)
        local, _ = H.load(HIST_FILE)
        if _hist_last_ts(remote) > _hist_last_ts(local):
            tmp = HIST_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(txt)
            os.replace(tmp, HIST_FILE)
            print("history restored from gist", flush=True)
    except Exception as e:
        print("history restore failed:", repr(e)[:200], file=sys.stderr)


def hist_push():
    if not BACKUP_ON:
        return
    try:
        with open(HIST_FILE, encoding="utf-8") as fh:
            txt = fh.read()
        json.loads(txt)
        _gh("PATCH", f"/gists/{GIST_ID}", {"files": {HIST_GIST_FILE: {"content": txt}}})
    except Exception as e:
        print("history backup failed:", repr(e)[:200], file=sys.stderr)


def hist_record():
    """هر بازسازیِ کامل یک رأی روزانه برای حساب‌ها؛ بازسازی ناقص/پرخطا ثبت نمی‌شود (history.py)"""
    try:
        import history as H
        res = H.record(HIST_FILE, REBUILD, tag="live", cfg=REBUILD.get("cfg"), rid=REBUILD.get("rid"))
        _VCACHE["ts"] = 0.0                                # مجوز معامله بعد از هر ثبت دوباره از تاریخچه خوانده شود
        INFO["hist"] = res.get("msg", "")
        print("history:", res.get("msg", ""), flush=True)
        if res.get("saved"):
            threading.Thread(target=hist_push, daemon=True).start()
            if HIST_NOTIFY and res.get("changes"):
                send("📚 تاریخچه\n" + html.escape(str(res["changes"]))[:3500], silent=True)
    except Exception as e:
        print("history record error:", repr(e)[:200], file=sys.stderr)


_VCACHE = {"ts": 0.0, "v": None}


def verified_now(ttl=60):
    """مجموعه‌ی تأییدشده‌ها برای مجوز معامله (کش ۶۰ ثانیه‌ای). None = تاریخچه ناخوانا ⇒ هیچ‌کس مجاز نیست."""
    if time.time() - _VCACHE["ts"] > ttl:
        try:
            import history as H
            _VCACHE["v"] = H.verified_set(HIST_FILE, max_stale_days=HIST_MAX_STALE_DAYS)
        except Exception as e:
            print("verified_now:", repr(e)[:200], file=sys.stderr)
            _VCACHE["v"] = None
        _VCACHE["ts"] = time.time()
    return _VCACHE["v"]


def trade_permit(addr, tr):
    """v79.3: (True, '') یا (False, دلیل) — مجوز ورود/افزایش در معامله‌ی خودکار. ردیابی و اعلان به این وابسته نیست."""
    if not TRADE_REQUIRE_VERIFIED:
        return True, ""
    if tr.get("relaxed"):
        return False, "حساب شل‌شده است"
    if tr.get("dropped"):
        return False, "حساب از فهرست خارج شده"
    if tr.get("fills_status") == "PARTIAL":
        return False, "داده‌ی fills ناقص است (PARTIAL)"
    if tr.get("insufficient"):
        return False, "نمونه‌ی آماری ناکافی (INSUFFICIENT_SAMPLE: کمتر از ۳ ضرر/سود)"
    v = verified_now()
    if v is None:
        return False, "تاریخچه ناخوانا است (Fail-closed)"
    if addr not in v:
        return False, "هنوز «تأییدشده» نیست (آزمایشی: کمتر از ۵ روز/نرخ قبولی کم/رأی کهنه)"
    return True, ""


def hist_txt(arg=""):
    try:
        import history as H
        if arg == "verified":
            v = H.verified_set(HIST_FILE)
            if v is None:
                return "❌ تاریخچه خراب/ناخوانا است؛ هیچ حسابی مجاز نیست."
            return "✅ تأییدشده‌ها:\n" + ("\n".join(f"<code>{html.escape(a)}</code>" for a in sorted(v)) or "(هنوز هیچ حسابی تأییدشده نیست)")
        return "<pre>" + html.escape(H.report(HIST_FILE)[:3500]) + "</pre>"
    except Exception as e:
        return f"❌ تاریخچه: {html.escape(repr(e)[:200])}"


def load_state():
    st = {}
    try:
        with open(STATE_FILE) as f:
            st = json.load(f)
    except Exception:
        pass
    INFO["state_src"] = "فایل محلی" if st.get("traders") else "هیچ (state تازه)"
    if BACKUP_ON:
        hist_pull()
        remote = gist_fetch()
        if isinstance(remote, dict) and remote.get("traders") and remote.get("saved_at", 0) > st.get("saved_at", 0):
            print("state restored from gist", flush=True)
            INFO["state_src"] = "Gist"
            st = remote
            BACKUP["hash"] = hashlib.sha1(_body(st).encode()).hexdigest()
    if st.get("traders") and time.time() - st.get("saved_at", time.time()) > STATE_MAX_AGE_H * 3600:
        st["pos"], st["seen"], st["fts"], st["cl_ann"], st["hr_pos"] = {}, {}, {}, {}, {}     # state کهنه: رویدادهای دوره‌ی خاموشی سیل نشوند؛ پوزیشن‌ها دوباره مبنا می‌شوند
        print(f"state older than {STATE_MAX_AGE_H:g}h: positions re-baselined", flush=True)
    return st


def save_state(st, backup=True):
    st["saved_at"] = time.time()
    tmp = STATE_FILE + ".tmp"
    with (trade.LOCK if trade else _NULL):              # v76: /panic و /trade در thread تلگرام st["trade"] را تغییر می‌دهند
        data = json.dumps(st)
    with open(tmp, "w") as f:
        f.write(data)
    os.replace(tmp, STATE_FILE)
    if backup:
        backup_async(st)


PENDING = deque()            # دستورهای /ban /unban /add؛ فقط در thread اصلی اعمال می‌شوند (جلوگیری از تغییر dict حین اسکن)


def _resolve(arg, st):
    a = arg.strip().lower()
    if ADDR_RE.match(a):
        return a
    if a.isdigit():
        for t in list((st.get("traders") or {}).values()):
            if t.get("rank") == int(a):
                return t["addr"]
    return None


def admin_cmd(cmd, text, st):
    if cmd == "/banned":
        ban, ex = st.get("banned", []), st.get("extra", [])
        if not ban and not ex:
            return "سیاه‌فهرست و فهرست دستی خالی است."
        out = []
        if ban:
            out += ["🚫 <b>سیاه‌فهرست</b>"] + [f"<code>{a}</code>" for a in ban]
        if ex:
            out += ["", "★ <b>دستی (/add)</b>"] + [f"<code>{a}</code>" for a in ex]
        return "\n".join(out)
    parts = text.split()
    a = _resolve(parts[1], st) if len(parts) > 1 else None
    if not a:
        return ("استفاده: <code>/ban 0x…</code> یا <code>/ban 5</code> (رتبه)\n"
                "<code>/unban 0x…</code> · <code>/add 0x…</code> (دنبال‌کردن دستی) · /banned")
    PENDING.append((cmd[1:], a))
    return {"/ban": f"🚫 <code>{short(a)}</code> از اسکن بعدی کنار گذاشته می‌شود و در بازسازی‌ها هم حذف می‌ماند.",
            "/unban": f"✅ <code>{short(a)}</code> از سیاه‌فهرست درآمد؛ اگر شرایط را داشته باشد در بازسازی بعدی فهرست برمی‌گردد.",
            "/add": f"★ <code>{short(a)}</code> از اسکن بعدی دنبال می‌شود."}[cmd]


def apply_pending(st):
    while PENDING:
        op, a = PENDING.popleft()
        ban, ex = st.setdefault("banned", []), st.setdefault("extra", [])
        if op == "ban":
            if a not in ban:
                ban.append(a)
            if a in ex:
                ex.remove(a)
            for key in ("traders", "pos", "seen"):
                (st.get(key) or {}).pop(a, None)
            LIVE.pop(a, None)
        elif op == "unban":
            if a in ban:
                ban.remove(a)
        elif op == "add":
            if a in ban:
                ban.remove(a)
            if a not in ex:
                ex.append(a)
            if st.get("lb_ts"):                         # قبل از اولین ساخت فهرست، traders را پر نکن (ساخت اولیه را نمی‌اندازد)
                st.setdefault("traders", {}).setdefault(a, dict(addr=a, name="دستی", rank="★", pnl=None, roi=0, av=0))


def alert_once(st, key, text, every):
    now = time.time()
    if now - st.get(key, 0) >= every and send(text):
        st[key] = now


def check_list_health(st, now):
    err = REBUILD.get("error")
    if err:
        REBUILD["error"] = None
        alert_once(st, "rb_alert", f"⚠️ بازسازی فهرست تریدرها ناموفق بود؛ فهرست قبلی نگه داشته شد.\n<code>{html.escape(err)}</code>", 3600)
    lb = st.get("lb_ts")
    if st.get("traders") and lb and now - lb > LIST_STALE_H * 3600:
        alert_once(st, "stale_alert", f"⚠️ فهرست تریدرها {(now - lb) / 3600:.0f} ساعت است به‌روز نشده (بازسازی ناموفق یا متوقف).", 12 * 3600)
    if BACKUP_ON and BACKUP["fails"] >= 5:
        alert_once(st, "bk_alert", f"⚠️ پشتیبان state روی Gist {BACKUP['fails']} بار پیاپی ناموفق بود (توکن/دسترسی را بررسی کن). آخرین خطا: {html.escape(BACKUP['err'] or '—')}\nبرای تشخیص دقیق در همین چت بزن: /gistcheck", 6 * 3600)


REBUILD = {"running": False, "result": None, "last_try": 0.0, "started": 0.0, "error": None}


def _rebuild_worker(exclude):
    _ctx.rebuild = True
    try:
        REBUILD["result"] = select_traders(exclude)
    except Exception as e:
        REBUILD["error"] = repr(e)[:200]
        print("rebuild error:", repr(e), file=sys.stderr)
    finally:
        REBUILD["running"] = False


def apply_selection(st, sel):
    top, total, passed = sel
    now = time.time()
    hist_record()                                     # v77.2: رأی روزانه‌ی همه‌ی حساب‌های استخر (قبل از هر بازگشت زودهنگام)
    if REBUILD.get("last"):
        st["last_filter"] = REBUILD["last"]               # بعد از ری‌استارت هم در /status دیده شود
    stt = REBUILD.get("stats") or {}
    prev_in = [a for a, t in (st.get("traders") or {}).items() if not t.get("dropped") and t.get("pnl") is not None]
    bad_err = bool(stt) and (stt["err1"] > 0.25 * max(stt["n1"], 1) or stt["err2"] > 0.25 * max(stt["n2"], 1))
    shrunk = REBUILD_MIN_KEEP > 0 and len(prev_in) >= 8 and len(top) < REBUILD_MIN_KEEP * len(prev_in)
    if prev_in and (bad_err or shrunk) and len(top) < len(prev_in):   # بازسازی مشکوک (خطای API یا فروریختن ناگهانی فهرست): فهرست قبلی را عوض نکن
        why = "خطای زیاد API" if bad_err else "تعداد ناگهان کم شد"
        REBUILD["error"] = (f"بازسازی مشکوک بود ({why}): {len(top)} نفر در برابر {len(prev_in)} نفر فهرست فعلی؛ فهرست قبلی نگه داشته شد و تا ~۱ ساعت دیگر دوباره تلاش می‌شود. "
                            + html.escape(REBUILD.get("last") or ""))
        st["lb_ts"] = now - LB_REFRESH_H * 3600 + 3600
        return
    if not top and st.get("traders"):                    # نتیجه‌ی خالی (معمولاً خطای API/شبکه): فهرست قبلی را پاک نکن
        REBUILD["error"] = "بازسازی فهرست خالی بود (احتمالاً مشکل API/شبکه)"
        return
    banned = set(st.get("banned", []))
    traders = {t["addr"]: t for t in top if t["addr"] not in banned}
    for a in EXTRA + st.get("extra", []):
        if a not in banned:
            traders.setdefault(a, dict(addr=a, name="دستی", rank="★", pnl=None, roi=0, av=0))
    for a, p in st.get("pos", {}).items():              # تریدر خارج‌شده ولی با پوزیشن اعلام‌شده: تا بسته‌شدنش دنبال می‌شود
        if a not in traders and any(v.get("ann", v.get("value", 0) >= MIN_NOTIONAL) for v in p.values()):
            old_t = dict((st.get("traders") or {}).get(a) or dict(addr=a, name="", av=0))
            old_t["dropped"] = True
            traders[a] = old_t
    first = not st.get("traders")
    st["traders"], st["lb_ts"], st["rc_ts"] = traders, now, now
    st["pos"] = {a: p for a, p in st.get("pos", {}).items() if a in traders}
    st["seen"] = {a: v for a, v in st.get("seen", {}).items() if a in traders}
    if not traders:
        print("هیچ تریدری فیلتر را رد نکرد؛ فیلترها را شل‌تر کن.", file=sys.stderr)
    elif first:
        if send(fmt_start(top, total, passed)):
            st["hb"] = now
    print(f"leaderboard: {total} rows, {passed} passed, tracking {len(traders)}", flush=True)


def run_once(st):
    global FETCH_SUCCEEDED
    now = time.time()
    apply_pending(st)
    if REBUILD["result"] is not None:                   # نتیجه‌ی بازسازی پس‌زمینه آماده است
        sel, REBUILD["result"] = REBUILD["result"], None
        apply_selection(st, sel)
    fresh_list = not st.get("traders")
    force = REBUILD.pop("force", False)
    short_list = (MIN_TOP > 0 and sum(1 for t in (st.get("traders") or {}).values() if not t.get("dropped")) < min(MIN_TOP, TOP_N)
                  and now - st.get("lb_ts", 0) > 3 * 3600)            # فهرست کمتر از حداقل: بازسازی زودتر (حداکثر هر ۳ ساعت)
    need = force or short_list or (not st.get("traders")) or now - st.get("lb_ts", 0) > LB_REFRESH_H * 3600
    if need and not REBUILD["running"] and (force or now - REBUILD["last_try"] > 600):
        REBUILD["last_try"] = now
        ft_edge_refresh(st)
        if BG and st.get("traders"):                    # اسکن عادی بلاک نمی‌شود
            REBUILD.update(running=True, started=now)
            threading.Thread(target=_rebuild_worker, args=(set(st.get("banned", [])),), daemon=True).start()
        else:                                           # اولین ساخت یا حالت GitHub Actions: هم‌زمان
            try:
                apply_selection(st, select_traders(set(st.get("banned", []))))
            except Exception as e:
                print("leaderboard error:", repr(e), file=sys.stderr)
                if not st.get("traders"):
                    send(f"⚠️ دریافت لیدربرد Hyperliquid ناموفق بود: {html.escape(repr(e)[:300])}")
                    return
                REBUILD["error"] = repr(e)[:200]
    st.setdefault("traders", {})                        # ساخت اولیه ناموفق + فاصله‌ی ۱۰ دقیقه‌ای تلاش مجدد → KeyError
    if RECHECK["result"] is not None:                   # نتیجه‌ی بررسی سلامت پس‌زمینه آماده است
        rc_res, RECHECK["result"] = RECHECK["result"], None
        apply_recheck(st, rc_res)
    if (RECHECK_MIN > 0 and st["traders"] and not REBUILD["running"] and not RECHECK["running"]
            and now - st.setdefault("rc_ts", now) > RECHECK_MIN * 60):
        st["rc_ts"] = now
        addrs = [a for a, t in st["traders"].items() if not t.get("dropped") and t.get("pnl") is not None]
        if BG:
            RECHECK["running"] = True
            threading.Thread(target=_recheck_worker, args=(addrs,), daemon=True).start()
        else:
            try:
                apply_recheck(st, recheck_traders(addrs))
            except Exception as e:
                print("recheck error:", repr(e), file=sys.stderr)
    check_list_health(st, now)
    st.setdefault("pos", {})
    prev_scan = INFO["last_scan"] or (now - 900)
    fails, blocks, fetched, rebased = 0, [], {}, 0
    for addr, tr in st["traders"].items():
        if (tr.get("dropped") and DROPPED_SCAN_EVERY > 1 and INFO["scans"] % DROPPED_SCAN_EVERY
                and not any(k.startswith(addr + ":") for k in ((st.get("trade") or {}).get("c") or {}))):
            continue                                    # v76: کاهش بار اسکن (۲۶ تریدر خارج‌شده)
        try:
            new, av = fetch_positions(addr)
            if isinstance(new, dict):
                st["fetch_ok"] = True
                FETCH_SUCCEEDED = True
            LIVE[addr] = new
            fetched[addr] = new
        except Exception as e:
            fails += 1
            print(f"{short(addr)}: {e!r}", file=sys.stderr)
            continue
        finally:
            time.sleep(0.2)
        old = st["pos"].get(addr)
        if old is None:                       # اولین مشاهده = فقط مبنا؛ اعلانِ پوزیشن‌های موجود نمی‌دهیم
            st["pos"][addr] = merge({}, new, [], opened=False)
            rebased += 1
            continue
        ev = diff(old, new)
        # A missing position is not considered closed until it is absent in two consecutive
        # successful position snapshots. A real closing fill remains an immediate confirmation.
        cp = st.setdefault("close_pending", {})
        pending_events = []
        confirmed = []
        for item in ev:
            if item[0] != "CLOSE":
                confirmed.append(item)
                continue
            key = f"{addr}:{item[1]}"
            count = int(cp.get(key, 0)) + 1
            cp[key] = count
            if count >= 2:
                confirmed.append(item)
                cp.pop(key, None)
        for coin in new:
            cp.pop(f"{addr}:{coin}", None)
        ev = confirmed
        if ev:
            seen = set(st.setdefault("seen", {}).get(addr, []))
            ev5 = [e + (ev_when(st, addr, e, prev_scan, seen),) for e in ev]
            blocks.append((addr, tr, ev5, av, old, new))
        else:
            merged = merge(old, new, [])
            for coin, rec in old.items():
                if coin not in new and st.get("close_pending", {}).get(f"{addr}:{coin}", 0) < 2:
                    merged[coin] = rec
            st["pos"][addr] = merged
    if (not fresh_list and not INFO.get("rebase_warned") and st["traders"]
            and rebased >= max(3, len(st["traders"]) // 2)):
        INFO["rebase_warned"] = True
        send("⚠️ <b>ری‌استارت بدون state قبلی</b>: پوزیشن‌های باز دوباره مبنا شدند (state از: "
             f"{INFO.get('state_src', '—')}). بستنِ پوزیشن‌هایی که قبل از این لحظه باز بودند فقط از «شبکه‌ی ایمنی fills» اعلام می‌شود"
             f"{'' if FILLS_SWEEP else ' (که الان خاموش است: FILLS_SWEEP=1)'}. پشتیبان Gist را درست کن تا تکرار نشود.", silent=True)
    events_total = sum(len(b[2]) for b in blocks)
    if trade:                                           # v76: قبل از ارسال تلگرام (کم‌ترین تأخیر)؛ idempotent است
        for b_addr, b_tr, b_ev5, b_av, _o, _n in blocks:
            try:
                trade.on_events(st, b_addr, b_tr, b_ev5, b_av, now)
            except Exception as e_:
                print("trade.on_events:", repr(e_), file=sys.stderr)
    mode = mode_now(st)
    vis = visible_blocks(blocks, mode)

    def commit():                                       # snapshotها فقط بعد از ارسال موفق (یا وقتی چیزی برای ارسال نیست) پیش می‌روند
        for addr, tr, ev5, av, old, new in blocks:
            merged = merge(old, new, [e[:4] for e in ev5])
            for coin_, rec_ in old.items():                     # v71: بستنِ در انتظارِ تأیید (غایب در یک اسنپ‌شات) با رویداد دیگرِ همین تریدر گم نشود
                if coin_ not in new and coin_ not in merged and int((st.get("close_pending") or {}).get(f"{addr}:{coin_}", 0)) >= 1:
                    merged[coin_] = rec_
            st["pos"][addr] = merged
            used = [x for e in ev5 for x in e[4][3]]            # fillهای اعلام‌شده
            st["seen"][addr] = (st["seen"].get(addr, []) + used)[-200:]
            record_events(st, addr, ev5, now)
            ft_record(st, addr, ev5, now)
            CLOSES_SRC["snapshot"] += sum(1 for e in ev5 if e[0] == "CLOSE")
            cann = st.setdefault("cl_ann", {})                  # زمان اعلان بستن؛ شبکه‌ی ایمنی fills تکراری نفرستد
            tms = int(time.time() * 1000)
            for e in ev5:
                if e[0] in ("CLOSE", "FLIP"):
                    cann[f"{addr}:{e[1]}"] = tms
                    accum_drop(st, addr, e[1])                      # v72: بستن اعلام شد؛ جمع بستن‌های جزئی پاک
            if len(cann) > 500:
                for key in sorted(cann, key=cann.get)[:len(cann) - 400]:
                    cann.pop(key, None)

    # Stable trade identity: one ID per position lifecycle, carried from OPEN through CLOSE.
    for addr, tr, ev5, av, old, new in blocks:
        for e in ev5:
            kind, coin, n, o = e[:4]
            if kind in ("OPEN", "FLIP") and n:
                n["trade_id"] = f"{addr[:8]}-{coin}-{int(time.time()*1000)}"
    if vis:
        if send_trade_events(vis, len(st["traders"]), st, silent=silent_for(vis, mode)):
            commit()
            st["hb"] = now
            for coin, sd, cls, n, usd in scan_clusters(vis):     # اعلان جریان تکراری برای همین ارز نیاید
                FLOW_LAST[(coin, sd, cls)] = now
        # اگر ارسال نشد، اسنپ‌شات‌های قدیمی می‌مانند تا بررسی بعدی دوباره تلاش شود
    elif blocks:
        commit()                                        # فقط رویدادهای پنهان‌شده با /mode closes
    if not vis and HEARTBEAT_MIN > 0 and st["traders"] and fails < len(st["traders"]) and now - st.get("hb", 0) >= HEARTBEAT_MIN * 60:
        if send(fmt_heartbeat(len(st["traders"]) - fails, sum(1 for t in st["traders"].values() if t.get("dropped"))), silent=True):
            st["hb"] = now
    if FLOW_ON and fetched:
        tnow = time.time()
        flow_record(fetched, tnow)
        alerts = flow_alerts(tnow, mode)
        if alerts:
            quiet = mode == "quiet" and all(al["kind"] == "RISE" for al in alerts)
            if send(fmt_flow(alerts, st["traders"]), silent=quiet):
                for al in alerts:
                    FLOW_LAST[(al["coin"], al["side"], al["kind"])] = tnow
    if fetched:
        try:
            fills_sweep(st, now)
        except Exception as e:
            print("fills sweep error:", repr(e), file=sys.stderr)
    if fetched:
        try:
            ft_update(st, now)
        except Exception as e:
            print("ft update error:", repr(e), file=sys.stderr)
    if trade and fetched:
        try:
            trade.tick(st, now)
        except Exception as e:
            print("trade tick error:", repr(e), file=sys.stderr)
    if LIQ_ON and fetched:
        ll = st.setdefault("liq_last", {})
        li = liq_scan(fetched, now, ll)
        if li and send(fmt_liq(li, st)):
            for it in li:
                ll[f"{it['addr']}:{it['coin']}"] = now
        for k in [k for k, v in ll.items() if now - v > 24 * 3600]:     # پاک‌سازی ورودی‌های قدیمی
            del ll[k]
    if DAILY_HOUR >= 0 and LIVE and st["traders"]:
        ir = datetime.now(IR)
        day = ir.strftime("%Y-%m-%d")
        if ir.hour == DAILY_HOUR and st.get("daily_day") != day and send(fmt_daily(st), silent=True):
            st["daily_day"] = day
    if HOURLY_MIN > 0 and LIVE and st["traders"] and fails < len(st["traders"]) and now - st.get("hr_ts", 0) >= HOURLY_MIN * 60:
        if send(fmt_hourly(st), silent=True):
            st["hr_ts"] = now
    INFO.update(last_scan=time.time(), fails=fails, scans=INFO["scans"] + 1, events=INFO["events"] + events_total)
    print(f"[{datetime.now(timezone.utc):%H:%M:%S}] scan: {len(st['traders'])} traders, {events_total} events, {fails} fails", flush=True)
    if st["traders"] and fails == len(st["traders"]):
        if now - st.get("fail_alert", 0) > 6 * 3600:
            st["fail_alert"] = now
            send("⚠️ همه‌ی درخواست‌های Hyperliquid ناموفق بود (شاید فیلتر/IP بلاک). اگر روی GitHub/Render است لاگ را ببین.")
    save_state(st)


def main():
    run_once(load_state())


def loop_forever():
    print(f"loop: هر {SCAN_EVERY} ثانیه | state={STATE_FILE}", flush=True)
    st = load_state()

    def _on_term(sig, frm):                              # Render با SIGTERM خاموش می‌کند: آخرین state را ذخیره و پشتیبان بگیر
        try:
            save_state(st, backup=False)
            backup_async(st, sync=True)
        finally:
            os._exit(0)
    try:
        signal.signal(signal.SIGTERM, _on_term)
    except Exception:
        pass
    port = os.getenv("PORT")
    if port:
        threading.Thread(target=serve_health, args=(int(port),), daemon=True).start()
        url = os.getenv("RENDER_EXTERNAL_URL")
        if url and os.getenv("SELF_PING", "1") == "1":
            threading.Thread(target=self_ping, args=(url,), daemon=True).start()
    if TOKEN and CHAT_IDS and not DRY_RUN:
        threading.Thread(target=poll_commands, args=(st,), daemon=True).start()
    while True:
        t0 = time.time()
        try:
            run_once(st)
        except Exception as e:
            print("!!! run error:", repr(e), file=sys.stderr, flush=True)
        time.sleep(max(5, SCAN_EVERY - (time.time() - t0)))


if __name__ == "__main__":
    if os.getenv("RUN_LOOP", "0") == "1":
        loop_forever()
    else:
        main()
