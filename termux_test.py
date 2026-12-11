#!/usr/bin/env python3
"""تست فیلتر انتخاب تریدر (v74) روی Termux — بدون تلگرام، بدون state، فقط select_traders.

اجرا:
  python termux_test.py                 # پروفایل quick (استخر ۴۷۰۰، مرحله‌ی ۲: ۳۰۰؛ حدود ۱٫۵ ساعت)
  python termux_test.py mini            # سریع: استخر ۳۰۰ / مرحله‌ی ۲: ۶۰ (~۱۴ دقیقه)
  python termux_test.py roi             # درصدمحور، کامل (~۱٫۵ ساعت)؛ roimini = نسخه‌ی سریع (~۱۴ دقیقه)
  python termux_test.py roi nohist      # بدون ثبت در history.json (آزمایش آزاد)
  python termux_test.py final           # همان تنظیمات render.yaml (کامل، کندتر)
  python termux_test.py strict          # مثل final ولی بدون شل‌شدن (MIN_TOP=0) = فقط قبول‌شده‌های واقعی
  python termux_test.py quick MIN_PF=1.3 MAX_DD=0.5   # هر متغیر محیطی را می‌شود روی پروفایل override کرد
خروجی کامل در result.txt کنار همین فایل نوشته می‌شود.
"""
import os, sys, io, time

FINAL = dict(TOP_N="10", RANK_DAYS="90", MIN_NOTIONAL="10000", MIN_PNL_VOL="0.002", MAX_DD="0.40", DD_TIERS="1",
             MAX_ORD_DAY="30", ROI_CROSSCHECK="1", MIN_ACCOUNT="100000", MIN_LIVE_AV="100000", MIN_ALLTIME_PNL="50000", MIN_AVG_AV="50000",
             MIN_PNL="30000", MIN_HISTORY_DAYS="90", MIN_PF="1.5", MIN_WINRATE="0.35", MIN_SHARPE="1.0",
             MIN_SMOOTH="0.50", MIN_CONS="0.55", MAX_ROI="10", MIN_TOP="5", MIN_PAYOFF="0.8", POOL_SIZE="1500",
             STAGE2_SIZE="300", RELAX_MAX_DD="0.40", POS_CORR_MAX="0.6")
PROFILES = {
    "final": {},
    "quick": dict(POOL_SIZE="4700", STAGE2_SIZE="300"),
    "mini": dict(POOL_SIZE="300", STAGE2_SIZE="60"),
    "strict": dict(MIN_TOP="0"),
    # پروفایل درصدمحور: شرط‌های دلاری پایین، ROI کف ۳۰٪، وزن سود دلاری صفر، PF حداقل ۱٫۸
    "roi": dict(POOL_SIZE="4700", STAGE2_SIZE="300", MIN_ACCOUNT="100000", MIN_LIVE_AV="100000", MIN_ALLTIME_PNL="10000", MIN_PNL="10000",
                MIN_AVG_AV="10000", MIN_ROI="0.30", W_PNL="0", W_ROI="0.20", MIN_PF="1.8", MAX_ORD_DAY="15"),
    "roimini": dict(POOL_SIZE="300", STAGE2_SIZE="60", MIN_ACCOUNT="100000", MIN_LIVE_AV="100000", MIN_ALLTIME_PNL="10000", MIN_PNL="10000",
                    MIN_AVG_AV="10000", MIN_ROI="0.30", W_PNL="0", W_ROI="0.20", MIN_PF="1.8", MAX_ORD_DAY="15"),
}

args = [x for x in sys.argv[1:] if x != "nohist"]
prof = "quick"
if args and "=" not in args[0]:
    prof = args.pop(0).lower()
if prof not in PROFILES:
    sys.exit(f"پروفایل نامعتبر: {prof} (final / quick / mini / strict / roi / roimini)")
cfg = dict(FINAL)
cfg.update(PROFILES[prof])
for a in args:
    k, _, v = a.partition("=")
    cfg[k.strip()] = v.strip()
for k, v in cfg.items():
    os.environ[k] = v                      # قبل از import (main.py در زمان import می‌خواند)
os.environ.update(DRY_RUN="1", RUN_LOOP="0", STATE_FILE="termux_test_state.json", TELEGRAM_TOKEN="", TELEGRAM_CHAT_ID="")
os.environ.pop("GIST_ID", None)
os.environ.pop("GIST_TOKEN", None)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "result.txt")


class Tee(io.TextIOBase):
    def __init__(self, *s):
        self.s = s

    def write(self, x):
        for s in self.s:
            s.write(x)
            s.flush()
        return len(x)


fh = open(OUT, "w", encoding="utf-8")
sys.stdout = Tee(sys.__stdout__, fh)
sys.stderr = Tee(sys.__stderr__, fh)

import main as M  # noqa: E402

print(f"=== termux_test · {M.VERSION} · profile={prof} · {time.strftime('%Y-%m-%d %H:%M:%S')} ===")
print("overrides:", " ".join(f"{k}={v}" for k, v in sorted(cfg.items())), "\n")
t0 = time.time()
top, n_rows, n_good = M.select_traders()
print(f"\n=== پایان در {time.time() - t0:.0f} ثانیه · ردیف لیدربرد {n_rows} · قبول‌شده (بدون شل‌شدن) {n_good} · انتخاب‌شده {len(top)} ===\n")

print("--- فهرست نهایی ---")
for t in top:
    tag = f"  [شل‌شده: {t['relaxed']}]" if t.get("relaxed") else "  [قبول واقعی]"
    sh = t.get("sharpe")
    cn = t.get("cons")
    print(f"#{t['rank']:>2} {t['addr'][:8]}…{t['addr'][-4:]}{tag}\n"
          f"     pnl={t['pnl']:,.0f} roi={t['roi']:.0%} mdd={t['mdd']:.0%} curdd={t.get('cur_dd', 0):.0%} "
          f"wr={t.get('wr', 0):.0%} pf={t.get('pf', 0):.2f} rate={t.get('rate', 0):.1f}/روز "
          f"sharpe={'-' if sh is None else f'{sh:.2f}'} cons={'-' if cn is None else f'{cn:.2f}'} "
          f"hist={t.get('hist_days', 0):.0f}d score={t.get('score', 0):.3f}")

print("\n--- خلاصه‌ی ردشده‌های مرحله‌ی ۲ (دلیل: تعداد) ---")
rej = M.REBUILD.get("rej2", [])
cnt = {}
for r in rej:
    cnt[r[0]] = cnt.get(r[0], 0) + 1
for k, v in sorted(cnt.items(), key=lambda x: -x[1]):
    print(f"{k:12s} {v}")
if not cnt:
    print("(هیچ)")

print("\n--- نمونه‌ی ردشده‌ها (addr, n, wr, pf, rate/روز, mdd, conc, pnl/vol) — حداکثر ۴ تا از هر دلیل ---")
seen = {}
for r in rej:
    seen[r[0]] = seen.get(r[0], 0) + 1
    if seen[r[0]] <= 4:
        print(f"{r[0]:12s} {r[1][:8]}…{r[1][-4:]} n={r[2]} wr={r[3]:.0%} pf={r[4]:.2f} rate={r[5]:.1f} mdd={r[6]:.0%} conc={r[7]:.2f} pv={r[8]:.4f}")

print("\n--- تاریخچه (v77) ---")
if "nohist" in sys.argv[1:]:
    print("nohist: ثبت تاریخچه خاموش است")
else:
    import history as H
    res = H.record(os.path.join(HERE, "history.json"), M.REBUILD, tag=prof, cfg=M.REBUILD.get("cfg"))
    print(res["msg"])
    if res["changes"]:
        print(res["changes"])
    print("جزئیات: python history_report.py  |  python history_report.py why 0x...")

print("\n--- خلاصه‌ی فارسی بازسازی ---")
print(M.REBUILD.get("last", ""))
print(f"\n(کپی کامل در: {OUT})")
