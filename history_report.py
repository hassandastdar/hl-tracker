#!/usr/bin/env python3
"""گزارش تاریخچه‌ی پایداری حساب‌ها (کنار termux_test.py).
  python history_report.py                 # رده‌بندی همه‌ی حساب‌ها (فقط بازسازی‌های هم‌تنظیمات با آخرین اجرا)
  python history_report.py --all           # بدون توجه به تفاوت تنظیمات
  python history_report.py why 0xآدرس      # سابقه‌ی یک حساب و علت رد/شل‌شدن
  python history_report.py verified        # فهرست آدرس‌های تأییدشده (برای کپی‌ترید)؛ اگر تاریخچه خراب بود خطا می‌دهد (Fail-closed)
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import history as H

path = os.getenv("HIST_FILE", os.path.join(HERE, "history.json"))
args = [a for a in sys.argv[1:] if a != "--all"]
allc = "--all" in sys.argv[1:]
if args[:1] == ["why"] and len(args) > 1:
    print(H.why(path, args[1], allc))
elif args[:1] == ["verified"]:
    v = H.verified_set(path, allc)
    if v is None:
        sys.exit("تاریخچه خراب/ناخوانا است؛ هیچ حسابی مجاز نیست.")
    print("\n".join(sorted(v)) or "(هنوز هیچ حسابی تأییدشده نیست)")
else:
    print(H.report(path, allc))
