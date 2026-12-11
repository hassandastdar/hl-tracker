#!/usr/bin/env python3
"""بررسی فقط‌خواندنی API واقعی (هیچ سفارشی ارسال نمی‌شود، بدون کلید خصوصی).
اجرا:  python readonly_check.py 0xآدرس_یک_حساب_با_پوزیشن_و_ترجیحاً_سفارش_باز
اگر آدرس ندادی، HL_ACCOUNT_ADDRESS خوانده می‌شود. هدف: مطمئن شدن از قالب داده‌هایی که معامله‌ی v79.3 به آن‌ها تکیه دارد."""
import os, sys
os.environ.update(DRY_RUN="1", RUN_LOOP="0", TELEGRAM_TOKEN="", TELEGRAM_CHAT_ID="", STATE_FILE="/tmp/_ro_state.json")
os.environ.pop("GIST_ID", None); os.environ.pop("GIST_TOKEN", None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import main as M

addr = (sys.argv[1] if len(sys.argv) > 1 else os.getenv("HL_ACCOUNT_ADDRESS", "")).strip().lower()
if not addr.startswith("0x") or len(addr) != 42:
    sys.exit("آدرس معتبر بده: python readonly_check.py 0x...")
bad = []
def chk(name, ok, detail=""):
    print(("✅ " if ok else "❌ ") + name + (f" — {detail}" if detail else ""))
    if not ok:
        bad.append(name)

try:
    pos, av = M.fetch_positions(addr)
    chk("clearinghouseState / ارزش حساب", av > 0 or not pos, f"accountValue={av:,.2f} · پوزیشن‌ها={len(pos)}")
    if pos:
        c, p = next(iter(pos.items()))
        chk("قالب پوزیشن (value/upnl/szi)", p["value"] > 0 and "upnl" in p, f"{c}: value={p['value']:,.0f} szi={p['szi']}")
except Exception as e:
    chk("clearinghouseState", False, repr(e)[:150])
try:
    oo = M.info({"type": "openOrders", "user": addr})
    ok = isinstance(oo, list) and all("sz" in o and "limitPx" in o for o in oo)
    chk("openOrders (sz/limitPx)", ok, f"{len(oo)} سفارش باز" + (f" · نمونه {oo[0]}" if oo else " (سفارشی برای دیدن قالب نبود)"))
except Exception as e:
    chk("openOrders", False, repr(e)[:150])
try:
    sp = M.info({"type": "spotClearinghouseState", "user": addr})
    chk("spotClearinghouseState", isinstance(sp, dict) and "balances" in sp, f"{len(sp.get('balances', []))} دارایی")
except Exception as e:
    chk("spotClearinghouseState", False, repr(e)[:150])
try:
    from hyperliquid.info import Info
    from hyperliquid.utils import constants
    inf = Info(constants.MAINNET_API_URL, skip_ws=True)
    chk("SDK: user_state", "marginSummary" in inf.user_state(addr))
    o2 = inf.open_orders(addr)
    chk("SDK: open_orders", isinstance(o2, list), f"{len(o2)} سفارش")
    chk("SDK: name_to_asset(BTC)", inf.name_to_asset("BTC") is not None)
except ImportError:
    chk("SDK hyperliquid نصب است (فقط برای معامله‌ی واقعی لازم)", False, "pip install hyperliquid-python-sdk")
except Exception as e:
    chk("SDK", False, repr(e)[:150])
print("\nنتیجه:", "همه‌چیز سالم ✅" if not bad else f"مشکل در: {', '.join(bad)}")
sys.exit(1 if bad else 0)
