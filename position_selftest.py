#!/usr/bin/env python3
"""تست آفلاین سود/زیان هر پوزیشن (v77.2) + بررسی زنده‌ی v79.1 (Live AV / زیان باز / Fail-closed) و انتخاب انتها‌به‌انتها با شبکه‌ی ساختگی."""
import os, sys, time
os.environ.update(DRY_RUN="1", RUN_LOOP="0", TELEGRAM_TOKEN="", TELEGRAM_CHAT_ID="", STATE_FILE="/tmp/_ps_state.json")
os.environ.pop("GIST_ID", None); os.environ.pop("GIST_TOKEN", None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import main as M

MIN = 60_000
def mk(trades):
    """trades: [(hold_min, pnl)] برای یک ارز؛ هر پوزیشن = یک fill باز + یک fill بسته"""
    fl, t, oid = [], int(time.time() * 1000) - 30 * 86_400_000, 0
    for hold, pnl in trades:
        oid += 1
        fl.append(dict(coin="BTC", time=t, px="100", sz="1", side="B", startPosition="0", closedPnl="0", fee="0", oid=oid, dir="Open Long"))
        oid += 1
        fl.append(dict(coin="BTC", time=t + hold * MIN, px="100", sz="1", side="A", startPosition="1", closedPnl=str(pnl), fee="0", oid=oid, dir="Close Long"))
        t += hold * MIN + 60 * MIN
    return fl

def run(trades):
    M.fetch_fills = lambda addr, since: (mk(trades), False)
    return M.analyze_fills("0xtest", 0)

# سالم: ضررها ریز و زود بسته می‌شوند
ok = run([(30, 100)] * 8 + [(20, -50)] * 4)
assert ok["pos_n"] == 12, ok["pos_n"]
assert abs(ok["loss_x"] - 1.0) < 1e-6 and ok["hold_x"] < 1.0 and ok["loss_gp"] < 0.1, ok
# مارتینگل: ۸ برد ریز، یک ضرر غول‌آسا که ۴۰ برابر بیشتر نگه داشته شده
bad = run([(30, 100)] * 8 + [(20, -5)] * 3 + [(1200, -2000)])
assert bad["loss_x"] > 3 and bad["loss_gp"] > 1 and bad["hold_x"] is not None, bad
print("loss_x ok=%.2f bad=%.2f | loss_gp ok=%.2f bad=%.2f | hold_x ok=%.2f bad=%s" % (ok["loss_x"], bad["loss_x"], ok["loss_gp"], bad["loss_gp"], ok["hold_x"], bad["hold_x"]))
# کم‌نمونه: کمتر از ۳ ضرر → None (رد نمی‌شود)
few = run([(30, 100)] * 5 + [(20, -50)] * 2)
assert few["loss_x"] is None and few["hold_x"] is None
# فیلتر
assert (M.MAX_LOSS_GP > 0 and bad["loss_gp"] > M.MAX_LOSS_GP) and not (ok["loss_gp"] > M.MAX_LOSS_GP)

# ---------------------------------------------------------------- v79.1: مرزها و ماندگاری فیلتر ضرر پوزیشن
edge = run([(30, 100)] * 8 + [(20, -5)] * 3 + [(1200, -2000)])
assert edge["loss_gp"] > M.MAX_LOSS_GP, edge                                      # ضرر غول‌آسا نسبت به کل سودِ برنده‌ها
slow = run([(30, 100)] * 6 + [(300, -10)] * 4)                                    # بازنده‌ها ۱۰ برابر طولانی‌تر نگه داشته می‌شوند
assert slow["hold_x"] > M.MAX_HOLD_X and slow["loss_gp"] < M.MAX_LOSS_GP, slow    # فقط hold_x این را می‌گیرد
assert M.MAX_LOSS_X == 12.0 and M.MAX_LOSS_GP == 0.35 and M.MAX_HOLD_X == 4.0      # آستانه‌های v79 دست نخورده
# loss_x = بدترین ضرر ÷ میانگین ضرر ≤ تعداد پوزیشن‌های ضررده؛ پس با MAX_LOSS_X=12 فقط وقتی می‌تواند فعال شود که ≥ ۱۳ ضرر داشته باشد
many = run([(30, 100)] * 8 + [(20, -1)] * 12 + [(20, -1000)])
assert many["loss_x"] <= 13 + 1e-9 and many["loss_x"] > M.MAX_LOSS_X, many["loss_x"]
assert bad["loss_x"] <= 4 and not (bad["loss_x"] > M.MAX_LOSS_X)                  # با ۴ ضرر، loss_x هرگز نمی‌تواند از ۴ بیشتر شود
print("position-loss thresholds preserved OK")

# ---------------------------------------------------------------- v79.1: live_gate
assert M.MIN_LIVE_AV == 100_000 and M.MIN_ACCOUNT == 100_000, (M.MIN_LIVE_AV, M.MIN_ACCOUNT)
POS = {}
def fp(addr):
    v = POS[addr]
    if isinstance(v, Exception):
        raise v
    return v
M.fetch_positions = fp
def gate(av, upnls=(), exc=None):
    POS["g"] = exc if exc else ({f"C{i}": dict(upnl=u) for i, u in enumerate(upnls)}, av)
    c = dict(addr="g", av=150_000)
    return M.live_gate(c), c
assert gate(100_000)[0] is None                       # دقیقاً روی حد = قبول
assert gate(99_999.99)[0] == "live_av"                # یک سنت کمتر = رد
assert gate(250_000)[0] is None and gate(250_000)[1]["live_ok"]
assert gate(0)[0] == "live_unchecked"                 # ارزش صفر = بررسی‌نشده، نه قبول
assert gate(0, exc=RuntimeError("net"))[0] == "live_unchecked"   # Fail-closed
r, c = gate(200_000, upnls=[-40_000, 5_000])          # زیان باز ۴۰k از ۲۰۰k = ۲۰٪ > ۱۵٪؛ سود باز کم نمی‌کند
assert r == "unreal_dd" and abs(c["unreal_dd"] - 0.2) < 1e-9 and not c["live_ok"], (r, c)
r, c = gate(200_000, upnls=[-30_000])                 # ۱۵٪ دقیقاً = قبول (فقط «بیشتر از» رد می‌شود)
assert r is None, (r, c)
r, c = gate(60_000, upnls=[-30_000])                  # هم ارزش کم هم زیان زیاد: دلیل اول ارزش زنده
assert r == "live_av"
M.MIN_LIVE_AV, saved = 0, M.MIN_LIVE_AV                # خاموش = هر ارزشی قبول، ولی زیان باز همچنان بررسی می‌شود
assert gate(10_000)[0] is None and gate(10_000, upnls=[-9_000])[0] == "unreal_dd"
M.MAX_UNREAL_DD, saved_u = 0, M.MAX_UNREAL_DD
POS["off"] = AssertionError("نباید درخواستی برود")
cc = dict(addr="off"); assert M.live_gate(cc) is None and cc["live_ok"]
M.MIN_LIVE_AV, M.MAX_UNREAL_DD = saved, saved_u
print("live_gate OK")

# ---------------------------------------------------------------- v79.1: انتخاب انتها‌به‌انتها (شبکه ساختگی)
import random
NOW = time.time()
def addr(i): return "0x" + format(i, "x").rjust(40, "0")
SC = {}      # addr -> dict(lb_av, live, wr, upnl, exc)
def row(a, av):
    return {"ethAddress": a, "displayName": "", "accountValue": str(av), "windowPerformances": [
        ["day", {"pnl": "0", "roi": "0", "vlm": "0"}],
        ["week", {"pnl": "5000", "roi": "0.02", "vlm": "1000000"}],
        ["month", {"pnl": "30000", "roi": "0.3", "vlm": "1000000"}],
        ["allTime", {"pnl": "200000", "roi": "1.0", "vlm": "9000000"}]]}
def scen(i, lb=150_000, live=150_000, wr=0.55, upnl=0.0, exc=None, young=False):
    SC[addr(i)] = dict(lb=lb, live=live, wr=wr, upnl=upnl, exc=exc, i=i, young=young)
scen(1)                                    # سالم
scen(2, live=60_000)                       # لیدربرد کهنه می‌گوید ۱۵۰k ولی زنده ۶۰k → رد
scen(3, exc=RuntimeError("timeout"))       # خواندن موقعیت‌ها شکست = رد (Fail-closed)
scen(4, live=200_000, upnl=-50_000)        # زیان باز ۲۵٪ → رد
scen(5, lb=80_000, live=300_000)           # زیر MIN_ACCOUNT در فیلتر اولیه → هرگز وارد استخر نمی‌شود
# ۶ تا ۹: سابقه‌ی ۶۰ روزه (< ۹۰) = ردشده‌ی نرم مرحله‌ی ۱ که فقط با شل‌شدن برای MIN_TOP وارد می‌شود
scen(6, young=True, live=70_000)           # شل‌شدنی با ارزش زنده‌ی کم → نباید وارد شود
scen(7, young=True, live=120_000)          # شل‌شدنی سالم → با علامت relaxed وارد می‌شود
scen(8, young=True, live=200_000, upnl=-60_000)   # شل‌شدنی با زیان باز ۳۰٪ → رد (v79 این را دور می‌زد)
scen(9, young=True, exc=RuntimeError("503"))      # شل‌شدنی با خطای خواندن → رد
M.get_json = lambda url, timeout=90: {"leaderboardRows": [row(a, v["lb"]) for a, v in SC.items()]}
M.info = lambda *a, **k: [dict(time=int(NOW * 1000 - 300 * 86_400_000))]   # verify_age: اولین fill ۳۰۰ روز پیش (v79.2: پاسخ خالی = بررسی‌نشده = رد)
def mk_pw(a, *_a, **_k):
    rnd = random.Random(SC[a]["i"]); g = int(NOW * 1000 // 86_400_000)
    ser = {g - k: rnd.gauss(0.004, 0.003) for k in range(90)}
    return dict(pnl=60_000.0, roi=0.5, roi_avg=0.5, twr=0.5, first=int(NOW * 1000 - (60 if SC[a]["young"] else 200) * 86_400_000), mdd_twr=0.1, mdd_usd=0.1,
                eq_ref=150_000.0, mdd=0.1, cur_dd=0.02, twr_ok=True, pnl_s=8_000.0, pnl_w=1_000.0, smooth=M._smooth(ser),
                coarse=False, netflow=0.0, flow_pct=0.0, avg_av=150_000.0, ser=ser)
M.pnl_window = mk_pw
def mk_af(a, since):
    return dict(n=100, closed=60, wr=SC[a]["wr"], wilson=0.4, pf=2.0, conc=0.1, cap=False, rate=5.0, active_days=30, dd_usd=1_000.0,
                vol=1e7, pv=0.01, ent={}, hold_med=60, hold_n=20, pos_n=40, loss_x=1.0, loss_gp=0.05, hold_x=0.7)
M.analyze_fills = mk_af
def mk_fp(a):
    z = SC[a]
    if z["exc"]:
        raise z["exc"]
    pos = {"ETH": dict(upnl=z["upnl"], szi=1.0, entry=1.0, value=1.0, lev=3, lt="cross", liq=None)} if z["upnl"] else {}
    return pos, float(z["live"])
M.fetch_positions = mk_fp
M.MIN_TOP, M.TOP_N, M.AGE_VERIFY = 5, 10, True
top, n_rows, n_good = M.select_traders()
got = {t["addr"]: t for t in top}
aud = M.REBUILD["audit"]; rej = {r[1]: r[0] for r in M.REBUILD["rej2"]}
assert addr(1) in got and not got[addr(1)].get("relaxed"), "سالم باید قبول واقعی باشد"
assert addr(2) not in got and rej[addr(2)] == "live_av", rej
assert addr(3) not in got and rej[addr(3)] == "live_unchecked", rej          # Fail-closed
assert addr(4) not in got and rej[addr(4)] == "unreal_dd", rej
assert addr(5) not in aud, "حساب زیر MIN_ACCOUNT نباید وارد استخر شود"
assert addr(6) not in got, "شل‌شده‌ی دارای ارزش زنده‌ی کم نباید وارد شود"
assert addr(7) in got and got[addr(7)].get("relaxed"), "شل‌شده‌ی سالم باید با علامت relaxed بیاید"
assert addr(8) not in got and addr(9) not in got, "شل‌شده‌ها هم باید زیان باز و Fail-closed را بگذرانند"
assert all(t.get("live_av", 0) >= M.MIN_LIVE_AV for t in top), [t.get("live_av") for t in top]
assert aud[addr(2)] == ("R2", "live_av") and aud[addr(3)] == ("R2", "live_unchecked") and aud[addr(1)][0] == "P" and aud[addr(7)][0] == "X"
assert "MIN_LIVE_AV" in M.REBUILD["cfg"] and M.REBUILD["cfg"]["MIN_LIVE_AV"] == 100_000       # در اثرانگشت تاریخچه
assert M.REBUILD["stats"]["err2"] >= 2, M.REBUILD["stats"]                    # خطاهای خواندن زنده در آمار خطا شمرده می‌شود
print("select_traders e2e OK:", sorted(t["rank"] for t in top), {k[-2:]: v for k, v in rej.items()})

# ---------------------------------------------------------------- v79.2: آزمایش‌های خصمانه (دور زدن فیلترها)
base = dict(n=100, closed=60, wr=0.55, wilson=0.4, pf=2.0, conc=0.1, cap=False, rate=5.0, active_days=30, dd_usd=1_000.0,
            vol=1e7, pv=0.01, ent={}, hold_med=60, hold_n=20, pos_n=40, loss_x=1.0, loss_gp=0.05, hold_x=0.7)
cc = dict(mdd=0.1)
assert M.hard_reason(cc, base) is None
for k, v, why in (("hold_x", 99, "holdloss"), ("loss_gp", 2.0, "holdloss"), ("cap", True, "holdloss_partial"), ("wr", 0.99, "unrealistic"),
                  ("rate", 99.0, "scalper"), ("pf", 0.5, "payoff")):
    assert M.hard_reason(cc, dict(base, **{k: v})) == why, (k, M.hard_reason(cc, dict(base, **{k: v})))
assert M.hard_reason(dict(mdd=1.5), base) == "invalid_dd"
assert M.holdloss_bad(dict(base, loss_x=None, loss_gp=None, hold_x=None)) is None     # کم‌نمونه (<۳ ضرر) مثل قبل رد نمی‌شود
print("hard_reason OK")
# انتها‌به‌انتها: شل‌شده با hold_x=۹۹، شل‌شده با fills ناقص، و خطای API در تأیید سابقه
scen(10, young=True); scen(11, young=True); scen(12, young=True); scen(13)
EXTRA = {addr(10): dict(hold_x=99.0), addr(11): dict(cap=True), addr(12): dict(), addr(13): dict(cap=True)}
_mk_af = M.analyze_fills
M.analyze_fills = lambda a, since: dict(mk_af(a, since), **EXTRA.get(a, {}))
for k in (1, 7):                                                    # قبلی‌ها سالم بمانند
    EXTRA.setdefault(addr(k), {})
top, _, _ = M.select_traders()
got = {t["addr"] for t in top}; rej = {r[1]: r[0] for r in M.REBUILD["rej2"]}
assert addr(10) not in got, "Backfill نباید hold_x=99 را بپذیرد"
assert addr(11) not in got, "fills ناقص نباید در Backfill پذیرفته شود"
assert addr(13) not in got and rej[addr(13)] == "holdloss_partial", rej   # مسیر عادی هم همین را می‌گوید
assert addr(12) in got and addr(1) in got and addr(7) in got
print("adversarial relaxed/partial OK")
# خطای API در verify_age = رد (قبلاً قبول)
_info = M.info
def boom(*a, **k): raise RuntimeError("503")
M.info = boom
top, _, _ = M.select_traders()
assert not any(t["addr"] == addr(1) for t in top), "سابقه تأییدنشده نباید وارد شود"
M.info = _info
c0 = dict(addr="0xage", first=0, first_trade=None)
M.info = lambda *a, **k: []
assert M.verify_age(dict(c0)) is False                              # پاسخ خالی = بررسی‌نشده
M.info = boom; cx = dict(c0); assert M.verify_age(cx) is False and cx["age_unchecked"]
M.info = lambda *a, **k: [dict(time=int(time.time() * 1000) - 200 * 86_400_000)]; cy = dict(c0, first=int(time.time() * 1000) - 250 * 86_400_000); assert M.verify_age(cy) is True
M.info = _info
print("verify_age fail-closed OK")

# ---------------------------------------------------------------- v79.3: INSUFFICIENT_SAMPLE و fills ناقص
for k in list(SC):
    if int(k, 16) > 9: del SC[k]
scen(20); scen(21); scen(22)
EXTRA.clear()
EXTRA.update({addr(20): dict(loss_x=None, loss_gp=None, hold_x=None),     # کمتر از ۳ ضرر
              addr(21): dict(cap=True)})                                    # fills ناقص
M.REJECT_PARTIAL = False
top, _, _ = M.select_traders()
tt = {t["addr"]: t for t in top}
assert addr(20) in tt and tt[addr(20)]["insufficient"] is True, "کم‌نمونه رد نمی‌شود ولی علامت می‌خورد"
assert addr(22) in tt and tt[addr(22)]["insufficient"] is False and tt[addr(22)]["fills_status"] == "COMPLETE"
assert addr(21) in tt and tt[addr(21)]["fills_status"] == "PARTIAL", "با REJECT_PARTIAL=0 ردیابی می‌ماند"
M.verified_now = lambda: {addr(20), addr(21), addr(22)}                    # حتی «تأییدشده» هم باشند:
assert not M.trade_permit(addr(20), tt[addr(20)])[0] and "INSUFFICIENT" in M.trade_permit(addr(20), tt[addr(20)])[1]
assert not M.trade_permit(addr(21), tt[addr(21)])[0] and "PARTIAL" in M.trade_permit(addr(21), tt[addr(21)])[1]
assert M.trade_permit(addr(22), tt[addr(22)])[0]
M.verified_now = lambda: None
assert not M.trade_permit(addr(22), tt[addr(22)])[0]                      # تاریخچه ناخوانا = Fail-closed
M.verified_now = lambda: set()
assert not M.trade_permit(addr(22), tt[addr(22)])[0]                      # آزمایشی
M.REJECT_PARTIAL = True
top, _, _ = M.select_traders(); assert addr(21) not in {t["addr"] for t in top}
print("insufficient/partial permit OK")
print("ALL OK")
