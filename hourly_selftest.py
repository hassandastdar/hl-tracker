#!/usr/bin/env python3
"""تست آفلاین شاخص‌های ساعتی (Whale Bias، HHI، تغییر پوزیشن) با داده‌ی ساختگی."""
import os, sys
os.environ.update(DRY_RUN="1", RUN_LOOP="0", TELEGRAM_TOKEN="", TELEGRAM_CHAT_ID="", STATE_FILE="/tmp/_hr_state.json")
os.environ.pop("GIST_ID", None); os.environ.pop("GIST_TOKEN", None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import main as M

def P(v, long=True): return dict(value=v, szi=(1 if long else -1))
M.LIVE.clear()
M.LIVE.update({
    "0xa": {"BTC": P(900_000), "ETH": P(100_000, False)},
    "0xb": {"BTC": P(500_000, False)},
    "0xc": {"SOL": P(300_000)},
    "0xd": {"BTC": P(50_000)},
    "0xe": {},
})
st = {"traders": {a: {"rank": i + 1} for i, a in enumerate(M.LIVE)}}
h = M.hourly_stats(st)
assert h["whale_share"] is not None and 0 <= h["whale_share"] <= 100, h
# سه تریدر بزرگ: a (۱M: ۹۰٪ لانگ)، b (۵۰۰k شورت)، c (۳۰۰k لانگ) → لانگ ۱.۲M در برابر شورت ۶۰۰k
assert abs(h["whale_share"] - 100 * 1_200_000 / 1_800_000) < 0.5, h["whale_share"]
assert 1 <= h["effective_n"] <= 4 + 1e-9 and 0 < h["hhi"] <= 1, h
assert h["nf"] == 1 and h["n"] == 5, h
c1 = M.hourly_position_change(st, h)
M.LIVE["0xa"]["BTC"] = P(0 + 20_000)       # کاهش بزرگ
M.LIVE["0xe"]["ETH"] = P(200_000, False)   # پوزیشن تازه
h2 = M.hourly_stats(st)
c2 = M.hourly_position_change(st, h2)
assert c2 is not None
print("hourly OK  whale=%.0f%% eff_n=%.2f" % (h["whale_share"], h["effective_n"]))

# ---------------------------------------------------------------- v79.1: موارد مرزی Whale Bias / HHI
def mkst(positions, ranks=None, dropped=()):
    M.LIVE.clear(); M.LIVE.update(positions)
    return {"traders": {a: {"rank": (ranks or {}).get(a, i + 1), **({"dropped": True} if a in dropped else {})} for i, a in enumerate(positions)}}
# یک تریدر: HHI=1، تعداد مؤثر=۱، وهیل ۱۰۰٪ لانگ
h1 = M.hourly_stats(mkst({"0xa": {"BTC": P(400_000)}}))
assert abs(h1["hhi"] - 1) < 1e-9 and abs(h1["effective_n"] - 1) < 1e-9 and abs(h1["whale_share"] - 100) < 1e-9, h1
# چهار تریدر هم‌اندازه: HHI=0.25، تعداد مؤثر=۴، سهم بزرگ‌ترین ۲۵٪
h4 = M.hourly_stats(mkst({c: {"BTC": P(200_000)} for c in "0xa 0xb 0xc 0xd".split()}))
assert abs(h4["hhi"] - 0.25) < 1e-9 and abs(h4["effective_n"] - 4) < 1e-9 and abs(h4["top_share"] - 25) < 1e-6, h4
# بدون هیچ پوزیشن: شاخص‌ها تعریف‌نشده، نه خطا
h0 = M.hourly_stats(mkst({"0xa": {}, "0xb": {}}))
assert h0["whale_share"] is None and h0["hhi"] == 0 and h0["effective_n"] == 0 and h0["nf"] == 2, h0
# وهیل = سه تریدر بزرگ از نظر ارزش، نه رتبه: رتبه‌ی ۱ کوچک و شورت است ولی سه نهنگ لانگ‌اند
hw = M.hourly_stats(mkst({"0xs": {"ETH": P(20_000, False)}, "0xw1": {"BTC": P(900_000)}, "0xw2": {"BTC": P(800_000)}, "0xw3": {"BTC": P(700_000)}},
                         ranks={"0xs": 1, "0xw1": 2, "0xw2": 3, "0xw3": 4}))
assert abs(hw["whale_share"] - 100) < 1e-9, hw
# تریدر حذف‌شده (dropped) و پوزیشن زیر آستانه‌ی MIN_NOTIONAL حساب نمی‌شوند
hd = M.hourly_stats(mkst({"0xa": {"BTC": P(500_000)}, "0xb": {"BTC": P(900_000, False)}, "0xc": {"SOL": P(M.MIN_NOTIONAL - 1, False)}}, dropped=("0xb",)))
assert hd["n"] == 2 and hd["S"] == 0 and hd["L"] == 500_000, hd
# سقف سهم هر تریدر: تریدر غول‌آسا نباید وزن‌دار بیش از ۳۰٪ شود (۴ تریدر × ۳۰٪ ≥ ۱۰۰٪)
hc = M.hourly_stats(mkst({"0xa": {"BTC": P(9_000_000)}, "0xb": {"ETH": P(100_000, False)}, "0xc": {"SOL": P(100_000, False)}, "0xd": {"BTC": P(100_000, False)}}))
if M.HOURLY_CAP_PCT > 0:
    assert hc["capped"] and hc["wL"] / (hc["wL"] + hc["wS"]) < 0.6 < hc["L"] / (hc["L"] + hc["S"]), hc
print("hourly edge cases OK")
