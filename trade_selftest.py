"""تست آفلاین ماژول معامله (بدون شبکه و بدون پول): python trade_selftest.py"""
import sys, os, time, json
d = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, d); os.chdir(d)
os.environ.pop("TRADE_LIVE", None); os.environ.pop("HL_API_SECRET", None)       # v79.1: پیش‌فرض باید DRY باشد
os.environ.update(TRADE_DRY_EQUITY="1000", STATE_FILE="trade_selftest_state.json")
import main as M, trade as T
sent = []
M.send = lambda text, chats=None, silent=False: sent.append(text) or True
MIDS = {"BTC": "100000", "ETH": "4000", "xyz:NVDA": "130"}
M.get_mids = lambda maxage=15: MIDS
M.info = lambda data, timeout=30, tries=4: {"balances": []}
pos = lambda szi, val, entry=100000: dict(szi=szi, value=val, entry=entry, lev=5)
A = "0x" + "a" * 40
VER = {A}
M.verified_now = lambda: VER                          # v79.3: مجوز معامله از تاریخچه (در تست‌ها دستی)
now = time.time()
def fresh():
    st = {"traders": {A: {"rank": 1}}}; T.command("/trade on", st); sent.clear(); return st
ev = lambda k, c, n, t=(): [(k, c, n, None, t)]
# age filter
st = fresh(); T.on_events(st, A, {"rank": 1}, ev("OPEN", "BTC", pos(1, 1e5), (int((now - 200) * 1000), True, None, [])), 5e5, now)
assert not st["trade"]["c"] and "ثانیه" in sent[-1]; print("age skip OK")
st = fresh(); T.on_events(st, A, {"rank": 1}, ev("OPEN", "BTC", pos(1, 1e5), (int((now - 20) * 1000), True, None, [])), 5e5, now)
assert st["trade"]["c"]; print("fresh entry OK")
# hold (scalper) filter
st = fresh(); T.on_events(st, A, {"rank": 1, "hold_med": 5, "hold_n": 20}, ev("OPEN", "BTC", pos(1, 1e5)), 5e5, now)
assert not st["trade"]["c"] and "اسکالپ" in sent[-1]; print("hold skip OK")
# delay filter (n>=5, avg directional 118 bps)
st = fresh(); T.on_events(st, A, {"rank": 1, "dl": [6, 800, 712, 3]}, ev("OPEN", "BTC", pos(1, 1e5)), 5e5, now)
assert not st["trade"]["c"] and "bps" in sent[-1]; print("delay skip OK")
st = fresh(); T.on_events(st, A, {"rank": 1, "dl": [4, 800, 712, 3]}, ev("OPEN", "BTC", pos(1, 1e5)), 5e5, now)
assert st["trade"]["c"]; print("delay n<5 ignored OK")
# unsupported coin
st = fresh(); T.on_events(st, A, {"rank": 1}, ev("OPEN", "xyz:NVDA", pos(1, 1e5, 130)), 5e5, now)
assert not st["trade"]["c"]; print("xyz skip OK")
# idempotent re-delivery of same OPEN
st = fresh(); e = ev("OPEN", "BTC", pos(1, 1e5))
T.on_events(st, A, {"rank": 1}, e, 5e5, now); a = dict(st["trade"]["sim"])
T.on_events(st, A, {"rank": 1}, e, 5e5, now + 5)
assert st["trade"]["sim"] == a; print("idempotent OK")
# stale trader (banned) -> contribution dropped & closed on tick
st = fresh(); T.on_events(st, A, {"rank": 1}, ev("OPEN", "BTC", pos(1, 1e5)), 5e5, now)
st["traders"] = {}
T.tick(st, now + 100)
assert not st["trade"]["c"] and not st["trade"]["sim"]; print("stale trader OK")
# v79.1: پیش‌فرض‌های ایمن
assert T.LIVE_ENV is False and not T.is_live(), "پیش‌فرض باید شبیه‌سازی (DRY) باشد"; print("default DRY OK")
# /trade off: ورود جدید ممنوع، ولی بستن پوزیشنِ کپی‌شده همچنان دنبال می‌شود
st = fresh(); T.on_events(st, A, {"rank": 1}, ev("OPEN", "BTC", pos(1, 1e5)), 5e5, now); assert st["trade"]["c"]
T.command("/trade off", st)
T.on_events(st, A, {"rank": 1}, ev("OPEN", "ETH", pos(1, 1e5, 4000)), 5e5, now); assert list(st["trade"]["c"]) == [f"{A}:BTC"], st["trade"]["c"]
T.on_events(st, A, {"rank": 1}, [("CLOSE", "BTC", None, pos(1, 1e5), ())], 5e5, now); assert not st["trade"]["c"]; print("off blocks entry, allows close OK")
# فقط رتبه‌ی ۱..TRADE_TOP و تریدر حذف‌نشده کپی می‌شود
st = fresh(); T.on_events(st, A, {"rank": T.TOP + 1}, ev("OPEN", "BTC", pos(1, 1e5)), 5e5, now); assert not st["trade"]["c"]
st = fresh(); T.on_events(st, A, {"rank": 1, "dropped": True}, ev("OPEN", "BTC", pos(1, 1e5)), 5e5, now); assert not st["trade"]["c"]; print("rank/dropped gate OK")
# سقف سایز هر پوزیشن: ارزش عظیم تریدر نسبت به حسابش بیشتر از MAX_POS_PCT سرمایه نمی‌شود
st = fresh(); T.on_events(st, A, {"rank": 1}, ev("OPEN", "BTC", pos(50, 5e6)), 1e5, now)
qty = abs(st["trade"]["c"][f"{A}:BTC"]); assert qty * 100000 <= T.MAX_POS_PCT * 1000 * 1.0001 and qty > 0, qty; print("position cap OK")
# ---------------------------------------------------------------- v79.3
# ۱-۳) مجوز بر اساس تاریخچه
for why_, tr_, ver_ in (("آزمایشی", {"rank": 1}, set()), ("شل‌شده", {"rank": 1, "relaxed": "x"}, {A}), ("نمونه‌ی ناکافی", {"rank": 1, "insufficient": True}, {A}),
                        ("ناقص", {"rank": 1, "fills_status": "PARTIAL"}, {A}), ("ناخوانا", {"rank": 1}, None)):
    VER = ver_; st = fresh(); T.on_events(st, A, tr_, ev("OPEN", "BTC", pos(1, 1e5)), 5e5, now)
    assert not st["trade"]["c"] and "مجوز" in sent[-1], (why_, sent[-1:])
VER = {A}; st = fresh(); T.on_events(st, A, {"rank": 1}, ev("OPEN", "BTC", pos(1, 1e5)), 5e5, now); assert st["trade"]["c"]
print("verified permit OK (verified yes; probation/relaxed/insufficient/partial/unreadable no)")
# خروج برای حسابی که مجوزش را از دست داده همچنان دنبال می‌شود
VER = set(); T.on_events(st, A, {"rank": 1}, [("CLOSE", "BTC", None, pos(1, 1e5), ())], 5e5, now); assert not st["trade"]["c"]; VER = {A}
# ۵-۷) مواجهه‌ی کل: دستی و سفارش در انتظار حساب می‌شوند؛ خطا = ورود ممنوع
st = fresh(); T.account_exposure = (lambda f: lambda st_: dict(f(st_)))(T.account_exposure)
real_exp = T.account_exposure
T.account_exposure = lambda st_: dict(total=950.0, manual=700.0, bot=0.0, pending=250.0, ok=True)      # حساب ۱۰۰۰$ و سقف ۱۰۰٪
T.on_events(st, A, {"rank": 1}, ev("OPEN", "BTC", pos(1, 1e5)), 5e5, now)
usd = abs(st["trade"]["c"].get(f"{A}:BTC", 0)) * 100000
assert 0 < usd <= 50 + 1e-6, usd; print("manual+pending exposure OK", round(usd, 2))
T.account_exposure = lambda st_: dict(total=1000.0, manual=1000.0, bot=0.0, pending=0.0, ok=True)       # پر
st = fresh(); T.on_events(st, A, {"rank": 1}, ev("OPEN", "BTC", pos(1, 1e5)), 5e5, now); assert not st["trade"]["c"]
T.account_exposure = lambda st_: dict(total=0.0, manual=0.0, bot=0.0, pending=0.0, ok=False)
st = fresh(); T.on_events(st, A, {"rank": 1}, ev("OPEN", "BTC", pos(1, 1e5)), 5e5, now); assert not st["trade"]["c"] and "Fail-closed" in sent[-1]
T.account_exposure = real_exp; print("exposure fail-closed OK")
# ۸) زیان روزانه: فقط پوزیشن ربات بسته می‌شود، دستی می‌ماند، و دوباره خودکار روشن نمی‌شود
st = fresh(); T.on_events(st, A, {"rank": 1}, ev("OPEN", "BTC", pos(1, 1e5)), 5e5, now)
bot = st["trade"]["c"][f"{A}:BTC"]; st["trade"]["sim"]["BTC"] = bot + 0.5; st["trade"]["sim"]["ETH"] = 2.0   # ۰٫۵ BTC و ETH دستی
msg = T.halt(st, now, "تست")
assert abs(st["trade"]["sim"]["BTC"] - 0.5) < 1e-9 and st["trade"]["sim"]["ETH"] == 2.0 and not st["trade"]["c"] and not st["trade"]["on"], st["trade"]
assert st["trade"]["halt"]; T.tick(st, now + 500); T.tick(st, now + 5000); assert not st["trade"]["on"]
T.on_events(st, A, {"rank": 1}, ev("OPEN", "BTC", pos(1, 1e5)), 5e5, now); assert not st["trade"]["c"]          # off = ورود ممنوع
T.command("/trade on", st); assert st["trade"]["on"] and st["trade"]["halt"] is None; print("daily-loss halt keeps manual OK")
# ۹) /panic فقط با تأیید، همه را می‌بندد
st = fresh(); st["trade"]["sim"].update(BTC=1.0, ETH=2.0)
r = T.command("/panic", st); assert "confirm" in r and st["trade"]["sim"]
r = T.command("/panic confirm", st); assert not st["trade"]["sim"] and not st["trade"]["on"]
r = T.command("/panic confirm", st); assert "منقضی" in r or "وجود ندارد" in r      # بدون درخواست تازه اجرا نمی‌شود
st = fresh(); st["trade"]["sim"].update(BTC=1.0); T.command("/panic", st); st["trade"]["preq"] -= 500
assert "منقضی" in T.command("/panic confirm", st) and st["trade"]["sim"]; print("panic confirm OK")
# live fake: failures -> backoff, orphan alert
class Info:
    asset_to_sz_decimals = {0: 5}
    def __init__(s, o): s.o = o
    def name_to_asset(s, c):
        if c != "BTC": raise KeyError(c)
        return 0
    def all_mids(s): return MIDS
    def open_orders(s, a): return list(getattr(s.o, "orders", []))
    def user_state(s, a): return {"marginSummary": {"accountValue": "1000"},
        "assetPositions": [{"position": {"coin": c, "szi": str(z)}} for c, z in s.o.pos.items()]}
class Fx:
    def __init__(s): s.pos, s.calls, s.info, s.fail = {}, [], Info(s), True
    def update_leverage(s, *a): pass
    def market_open(s, coin, buy, sz, px, slip):
        s.calls.append(coin)
        if s.fail: return {"status": "ok", "response": {"data": {"statuses": [{"error": "Insufficient margin"}]}}}
        s.pos[coin] = sz; return {"status": "ok", "response": {"data": {"statuses": [{"filled": {"totalSz": str(sz), "avgPx": "1"}}]}}}
    def market_close(s, coin, *a): s.pos.pop(coin, None); return None
T.ACCOUNT, T.SECRET, T.LIVE_ENV = "0x" + "1" * 40, "k", True
fx = Fx(); T._EX = fx
st = fresh(); st["trade"]["orph"] = {}
T.on_events(st, A, {"rank": 1}, ev("OPEN", "BTC", pos(1, 1e5)), 5e5, now)   # fail #1
for i in range(1, 4): T.reconcile(st, now + 61 * i)                        # fail #2,#3 -> backoff
n_calls = len(fx.calls); print("calls", n_calls, "bo", st["trade"]["bo"])
assert n_calls == 3 and any("متوقف شد" in x for x in sent)
T.reconcile(st, now + 61 * 4); assert len(fx.calls) == n_calls, "no calls during backoff"
fx.fail = False; T.reconcile(st, now + BACK if (BACK := 61 * 3 + 700) else 0)
assert fx.pos.get("BTC"), fx.pos; print("backoff+recovery OK")
# orphan
fx.pos["ETH"] = 1.0; sent.clear(); st["trade"]["last"] = 0
T.tick(st, now + 5000)
assert any("نمی‌شناسد" in x for x in sent); print("orphan alert OK")
# save_state works with lock
M.save_state(st, backup=False); json.load(open("trade_selftest_state.json")); print("save_state OK")
print("ALL OK")

os.remove("trade_selftest_state.json")
