"""ماژول معامله‌ی خودکار (کپی‌تریدینگ) برای ردیاب Hyperliquid — v76.

اصل کار: هر رویداد تریدرهای رتبه‌ی ≤ TRADE_TOP «سهم» آن تریدر را در پوزیشن مطلوب ما تغییر می‌دهد
(سایز نسبی به حساب خودمان). سپس reconcile اختلاف «مطلوب» و «واقعی» را با سفارش بازار می‌بندد؛
بنابراین تکراری‌شدن سفارش بعد از ری‌استارت یا پر نشدن جزئی خودبه‌خود اصلاح می‌شود.

دو قفل برای معامله‌ی واقعی: TRADE_LIVE=1 (فقط در Render؛ از تلگرام روشن نمی‌شود) و دستور /trade on.
بدون TRADE_LIVE=1 یا بدون کلیدها همه‌چیز «DRY» است: شبیه‌سازی + پیام تلگرام، بدون هیچ سفارشی.

فیلترهای ورود (فقط برای ورود جدید؛ خروج و کاهش همیشه دنبال می‌شود):
  رتبه ≤ TOP · تریدر خارج‌نشده · رویداد تازه (TRADE_MAX_AGE_S) · مدت نگهداری میانه ≥ TRADE_MIN_HOLD_MIN ·
  تأخیر ورودِ به‌ضررِ کپی‌کننده ≤ TRADE_MAX_DELAY_BPS · ارز پشتیبانی‌شده (نه xyz:/HIP-3 و اسپات) ·
  فاصله‌ی قیمت از ورود تریدر ≤ TRADE_MAX_SLIP_PCT · سقف هر پوزیشن/کل/اهرم.
"""
import html, json, os, threading, time
from datetime import datetime, timezone

M = None                                            # ماژول main (از main.py تزریق می‌شود)
LOCK = threading.RLock()                            # main.save_state هم از همین قفل استفاده می‌کند


def _f(k, d):
    return float(os.getenv(k, d))


TOP = int(_f("TRADE_TOP", 5))                        # فقط تریدرهای رتبه‌ی ۱..TOP کپی می‌شوند
SCALE = _f("TRADE_SCALE", 1.0)                       # ضریب روی سهم نسبی (۱ = همان درصدِ حسابِ تریدر)
MAX_LEV = _f("TRADE_MAX_LEV", 3)                     # سقف اهرم
MAX_POS_PCT = _f("TRADE_MAX_POS_PCT", 20) / 100      # سقف ارزش هر پوزیشن (٪ از سرمایه)
MAX_EXPO_PCT = _f("TRADE_MAX_EXPO_PCT", 100) / 100   # سقف جمع ارزش همه‌ی پوزیشن‌ها (٪ از سرمایه)
MIN_USD = _f("TRADE_MIN_USD", 11)                    # حداقل ارزش سفارش (Hyperliquid ≈ ۱۰ دلار)
MAX_SLIP = _f("TRADE_MAX_SLIP_PCT", 0.5) / 100       # ورودی با فاصله‌ی بیشتر از این از قیمت ورود تریدر انجام نمی‌شود
ORDER_SLIP = _f("TRADE_ORDER_SLIP_PCT", 1.0) / 100   # سقف لغزش سفارش بازار
DAILY_LOSS = _f("TRADE_DAILY_LOSS_PCT", 5) / 100     # افت سرمایه‌ی روزانه که panic خودکار می‌زند (۰ = خاموش)
MAX_AGE_S = _f("TRADE_MAX_AGE_S", 90)                # ورود برای رویداد قدیمی‌تر از این (ثانیه) انجام نمی‌شود (۰ = خاموش)
MIN_HOLD_MIN = _f("TRADE_MIN_HOLD_MIN", 30)          # تریدری که میانه‌ی نگهداری‌اش کمتر است (اسکالپ) کپی نمی‌شود (۰ = خاموش)
MAX_DELAY_BPS = _f("TRADE_MAX_DELAY_BPS", 100)       # میانگین تأخیر ورودِ به‌ضرر کپی‌کننده (bps) بالاتر از این = رد (۰ = خاموش)
RECON_S = _f("TRADE_RECONCILE_S", 60)
DRY_EQUITY = _f("TRADE_DRY_EQUITY", 1000)            # سرمایه‌ی فرضی در حالت DRY
ACCOUNT = os.getenv("HL_ACCOUNT_ADDRESS", "").strip().lower()
SECRET = os.getenv("HL_API_SECRET", "").strip()      # کلید «API wallet» (فقط معامله؛ بدون برداشت)
TESTNET = os.getenv("TRADE_TESTNET", "0") == "1"
LIVE_ENV = os.getenv("TRADE_LIVE", "0") == "1"
FAIL_MAX, BACKOFF_S = 3, 600                         # ۳ خطای پشت‌سرهم برای یک ارز = ۱۰ دقیقه توقف همان ارز + هشدار
_EX = None


def is_live():
    return bool(LIVE_ENV and ACCOUNT and SECRET)


def ts(st):
    t = st.setdefault("trade", {})
    for k, v in (("on", False), ("halt", None), ("preq", 0.0), ("c", {}), ("sim", {}), ("managed", []), ("lev", {}), ("day", ""), ("eq0", 0.0),
                 ("last", 0.0), ("fail", {}), ("bo", {}), ("orph", {})):
        t.setdefault(k, v)
    return t


def ex():
    global _EX
    if _EX is None:
        from hyperliquid.exchange import Exchange          # فقط در حالت واقعی لازم است (requirements.txt)
        from hyperliquid.utils import constants
        import eth_account
        base = constants.TESTNET_API_URL if TESTNET else constants.MAINNET_API_URL
        _EX = Exchange(eth_account.Account.from_key(SECRET), base, account_address=ACCOUNT)
    return _EX


def mode_txt():
    if not is_live():
        why = "" if LIVE_ENV else " (TRADE_LIVE=1 تنظیم نشده)"
        if LIVE_ENV and not (ACCOUNT and SECRET):
            why = " (HL_ACCOUNT_ADDRESS/HL_API_SECRET تنظیم نشده)"
        return "DRY — فقط شبیه‌سازی، بدون سفارش واقعی" + why
    return "LIVE روی " + ("testnet" if TESTNET else "mainnet") + " — سفارش واقعی"


def say(text, silent=False):
    try:
        M.send(text, silent=silent)
    except Exception as e:
        print("trade send:", repr(e))


def mids():
    if is_live():
        try:
            return ex().info.all_mids()
        except Exception as e:
            print("trade mids:", repr(e))
    return M.get_mids()


def px(coin, m=None):
    try:
        return float((m if m is not None else mids()).get(coin) or 0)
    except (TypeError, ValueError):
        return 0.0


def supported(coin):
    """ارزهای dex سفارشی (xyz:NVDA)، اسپات (@107) و ارزهایی که SDK نمی‌شناسد کپی نمی‌شوند"""
    if ":" in coin or coin.startswith("@"):
        return False
    if is_live():
        try:
            ex().info.name_to_asset(coin)
        except Exception:
            return False
    return True


def equity(st):
    """سرمایه‌ی فعلی؛ None = خواندن ناموفق (هیچ‌وقت ۰ فرض نمی‌شود)"""
    if not is_live():
        return DRY_EQUITY
    try:
        v = float(ex().info.user_state(ACCOUNT)["marginSummary"]["accountValue"])
        return v if v > 0 else None
    except Exception as e:
        print("trade equity:", repr(e))
        return None


def actual(st):
    """{coin: szi} پوزیشن‌های واقعی حساب (یا شبیه‌سازی‌شده در DRY)؛ None = خواندن ناموفق"""
    if not is_live():
        return dict(ts(st)["sim"])
    try:
        out = {}
        for ap in ex().info.user_state(ACCOUNT).get("assetPositions", []):
            p = ap.get("position", ap)
            z = float(p["szi"])
            if z:
                out[p["coin"]] = z
        return out
    except Exception as e:
        print("trade actual:", repr(e))
        return None


def account_exposure(st):
    """v79.3: مواجهه‌ی واقعی کل حساب (دلار) = پوزیشن‌های واقعی (دستی + ربات) + سفارش‌های باز.
    dict(total, manual, bot, pending, ok). ok=False (خواندن ناموفق/ناقص) ⇒ ورود جدید ممنوع (Fail-closed)."""
    t = ts(st)
    bot_coins = set(t["managed"]) | set(desired_net(t))
    try:
        m = mids()
        if not is_live():
            vals = {c: abs(z) * px(c, m) for c, z in t["sim"].items()}
            pend = float(t.get("pend_sim", 0.0))
            man = float(t.get("manual_sim", 0.0))
        else:
            vals, pend, man = {}, 0.0, 0.0
            info = ex().info
            for ap in info.user_state(ACCOUNT).get("assetPositions", []):
                p = ap.get("position", ap)
                if float(p["szi"]):
                    vals[p["coin"]] = abs(float(p.get("positionValue") or 0))
            for o in info.open_orders(ACCOUNT):
                pend += abs(float(o["sz"])) * float(o["limitPx"])
        bot = sum(v for c, v in vals.items() if c in bot_coins)
        manual = man + sum(v for c, v in vals.items() if c not in bot_coins)
        return dict(total=bot + manual + pend, manual=manual, bot=bot, pending=pend, ok=True)
    except Exception as e:
        print("trade exposure:", repr(e))
        return dict(total=0.0, manual=0.0, bot=0.0, pending=0.0, ok=False)


def desired_net(t):
    d = {}
    for key, sz in t["c"].items():
        coin = key.split(":", 1)[1]
        d[coin] = d.get(coin, 0.0) + sz
    return d


def trader_equity(addr, av, tr):
    """ارزش واقعی حساب تریدر: پرپ + USDC اسپات (ممکن است در clearinghouse فقط پرپ باشد)؛
    بزرگ‌ترین مقدار بین منابع (محافظه‌کارانه: سایز ما را بزرگ نمی‌کند)"""
    best = float(av or 0)
    try:
        best = max(best, float(tr.get("av") or 0))
    except (TypeError, ValueError):
        pass
    try:
        sp = M.info({"type": "spotClearinghouseState", "user": addr}, timeout=10, tries=1)
        usdc = sum(float(b.get("total") or 0) for b in (sp or {}).get("balances", []) if b.get("coin") == "USDC")
        best = max(best, float(av or 0) + usdc)
    except Exception as e:
        print("trade spot:", repr(e))
    return best


def quality_ok(tr):
    """(True, '') یا (False, دلیل) — فقط برای ورودهای جدید"""
    hm, hn = tr.get("hold_med"), tr.get("hold_n", 0)
    if MIN_HOLD_MIN > 0 and hm is not None and hn >= 3 and hm < MIN_HOLD_MIN:
        return False, f"میانه‌ی نگهداری {hm:.0f} دقیقه (کمتر از {MIN_HOLD_MIN:g}) — احتمالاً اسکالپ"
    dl = tr.get("dl")
    if MAX_DELAY_BPS > 0 and dl and dl[0] >= 5 and dl[2] / dl[0] > MAX_DELAY_BPS:
        return False, f"تأخیر ورود به‌ضرر کپی‌کننده {dl[2] / dl[0]:.0f} bps (حد {MAX_DELAY_BPS:g})"
    return True, ""


def on_events(st, addr, tr, ev5, av, now):
    """قبل از ارسال اعلان صدا زده می‌شود (کم‌ترین تأخیر). idempotent: هر بار سهم را از وضعیت جدید تریدر می‌سازد،
    پس تکرار رویداد (مثلاً بعد از ارسال ناموفق تلگرام) سفارش اضافه نمی‌سازد. سفارشی نمی‌فرستد؛ reconcile می‌فرستد."""
    with LOCK:
        t = ts(st)
        rank = tr.get("rank")
        follow = isinstance(rank, int) and rank <= TOP and not tr.get("dropped")
        if not (follow or any(f"{addr}:{e[1]}" in t["c"] for e in ev5)):
            return
        eq = equity(st)
        m = mids()
        changed = False
        if any(e[0] in ("OPEN", "ADD", "REDUCE", "FLIP") for e in ev5):
            av = trader_equity(addr, av, tr)
        q_ok, q_why = quality_ok(tr)
        p_ok, p_why = M.trade_permit(addr, tr) if hasattr(M, "trade_permit") else (True, "")      # v79.3: مجوز تاریخچه
        exp = None
        for e in ev5:
            k, coin, n, o = e[0], e[1], e[2], e[3]
            key = f"{addr}:{coin}"
            have = key in t["c"]
            if k == "CLOSE":
                if have:
                    del t["c"][key]
                    changed = True
                continue
            if k == "FLIP" and have:                       # معکوس: سهم قبلی بسته؛ ورودِ جدید فقط اگر مجاز باشد
                del t["c"][key]
                have, changed = False, True
            if k in ("ADD", "REDUCE") and not have:
                continue                                    # پوزیشنی که از ابتدا کپی نکرده‌ایم، با ADD/REDUCE وارد نمی‌شود
            entering = k in ("OPEN", "FLIP", "ADD")
            if entering and not (t["on"] and follow):
                continue                                    # off = ورود/افزایش جدید ممنوع؛ خروج و کاهش همچنان دنبال می‌شود
            if not n or eq is None or not av or av <= 0:
                continue
            if entering and not p_ok:                       # v79.3: آزمایشی/شل‌شده/نمونه‌ی ناکافی/fills ناقص = فقط مشاهده
                say(f"⏭️ <b>ورود رد شد</b> {html.escape(coin)} (رتبه {rank}) — بدون مجوز معامله: {html.escape(p_why)}", silent=True)
                continue
            if k in ("OPEN", "FLIP"):                       # فیلترهای ورودِ جدید
                why = None
                tt = e[4] if len(e) > 4 else None
                age = (now - tt[0] / 1000.0) if tt and tt[0] else 0
                if not supported(coin):
                    why = "ارز پشتیبانی‌نشده (dex سفارشی/اسپات)"
                elif not q_ok:
                    why = q_why
                elif MAX_AGE_S > 0 and age > MAX_AGE_S:
                    why = f"رویداد {age:.0f} ثانیه پیش بود (حد {MAX_AGE_S:g})"
                if why is None and not TESTNET and n.get("entry"):
                    p0 = px(coin, m)
                    gap = abs(p0 - n["entry"]) / n["entry"] if p0 > 0 else 0
                    if gap > MAX_SLIP:
                        why = f"قیمت {gap * 100:.2f}٪ از ورود تریدر دور است (حد {MAX_SLIP * 100:.2f}٪)"
                if why:
                    say(f"⏭️ <b>ورود رد شد</b> {html.escape(coin)} (رتبه {rank}) — {html.escape(why)}", silent=True)
                    continue
            p = px(coin, m)
            if p <= 0:
                continue
            usd = min(n["value"] / av * eq * SCALE, MAX_POS_PCT * eq)
            others = sum(abs(v) * px(kk.split(":", 1)[1], m) for kk, v in t["c"].items() if kk != key)
            if entering:                                     # v79.3: سقف روی مواجهه‌ی واقعی کل حساب (دستی + ربات + سفارش‌های باز)؛ نامعلوم = ورود ممنوع
                if exp is None:
                    exp = account_exposure(st)
                if not exp["ok"]:
                    say(f"⏭️ <b>ورود رد شد</b> {html.escape(coin)} — مواجهه‌ی حساب خوانده نشد (Fail-closed).", silent=True)
                    continue
                own = abs(t["c"].get(key, 0.0)) * p
                others = max(others, exp["total"] - own)
            usd = min(usd, MAX_EXPO_PCT * eq - others)
            if usd < MIN_USD:
                if have and k == "REDUCE":
                    del t["c"][key]
                    changed = True
                elif entering:
                    say(f"⏭️ <b>ورود رد شد</b> {html.escape(coin)} — سایز محاسبه‌شده ({usd:,.0f}$) کمتر از حداقل یا سقف ریسک پر است.", silent=True)
                continue
            t["c"][key] = (1 if n["szi"] > 0 else -1) * usd / p
            lv = n.get("lev")
            t["lev"][coin] = max(1, int(min(float(lv) if lv else 1, MAX_LEV)))
            changed = True
        if changed:
            reconcile(st, now)


def _fmt_res(r):
    """(ok, توضیح) از پاسخ SDK؛ r=None یعنی پوزیشنی برای بستن نبود"""
    if r is None:
        return True, "چیزی برای بستن نبود"
    try:
        if r.get("status") != "ok":
            return False, json.dumps(r, ensure_ascii=False)[:200]
        sts = r["response"]["data"]["statuses"]
        errs = [s["error"] for s in sts if "error" in s]
        if errs:
            return False, str(errs[0])[:200]
        f = next((s["filled"] for s in sts if "filled" in s), None)
        return True, (f"پر شد {f['totalSz']} @ {f['avgPx']}" if f else "ثبت شد")
    except Exception:
        return False, repr(r)[:200]


def _failed(t, coin, now, what):
    """شمارش خطا؛ بعد از FAIL_MAX بار همان ارز BACKOFF_S ثانیه متوقف و هشدار داده می‌شود"""
    n = t["fail"][coin] = t["fail"].get(coin, 0) + 1
    if n >= FAIL_MAX:
        t["fail"][coin] = 0
        t["bo"][coin] = now + BACKOFF_S
        say(f"⛔ <b>{html.escape(coin)}</b>: {FAIL_MAX} بار پشت‌سرهم سفارش ناموفق ({html.escape(str(what)[:120])}). "
            f"{BACKOFF_S // 60} دقیقه متوقف شد. اگر پوزیشن باز است دستی بررسی کن یا /panic بزن.")


def reconcile(st, now, force=False):
    with LOCK:
        t = ts(st)
        t["last"] = now
        des = desired_net(t)
        act = actual(st)
        if act is None:
            return
        m = mids()
        for coin in sorted(set(des) | set(t["managed"])):
            d, a = des.get(coin, 0.0), act.get(coin, 0.0)
            p = px(coin, m)
            if d == 0 and a == 0:
                if coin in t["managed"]:
                    t["managed"].remove(coin)
                t["fail"].pop(coin, None)
                continue
            if p <= 0 or now < t["bo"].get(coin, 0):
                continue
            delta = d - a
            if d != 0 and abs(delta) * p < max(MIN_USD, 0.05 * abs(d) * p):
                continue                                    # اختلاف ناچیز (گرد‌کردن/پر شدن جزئی)
            if coin not in t["managed"]:
                t["managed"].append(coin)
            side = "خرید" if delta > 0 else "فروش"
            tag = "💱" if is_live() else "🧪 [DRY]"
            try:
                if not is_live():
                    if d == 0:
                        t["sim"].pop(coin, None)
                        say(f"{tag} <b>بستن کامل</b> {html.escape(coin)} · ≈{abs(a) * p:,.0f}$")
                    else:
                        t["sim"][coin] = round(a + delta, 8)
                        say(f"{tag} <b>{side}</b> {html.escape(coin)} · ≈{abs(delta) * p:,.0f}$ (هدف {d * p:+,.0f}$)")
                    continue
                e = ex()
                if d == 0:
                    ok, msg = _fmt_res(e.market_close(coin, None, None, ORDER_SLIP))
                    say(f"{tag} <b>بستن کامل</b> {html.escape(coin)} — {'✅' if ok else '❌'} {html.escape(msg)}")
                else:
                    dec = e.info.asset_to_sz_decimals[e.info.name_to_asset(coin)]
                    sz = round(abs(delta), dec)
                    if sz <= 0:
                        continue
                    if a == 0 or (a > 0) != (d > 0):
                        e.update_leverage(int(t["lev"].get(coin, 1)), coin, False)   # ایزوله
                    ok, msg = _fmt_res(e.market_open(coin, delta > 0, sz, None, ORDER_SLIP))
                    say(f"{tag} <b>{side}</b> {html.escape(coin)} · {sz} (≈{sz * p:,.0f}$) — {'✅' if ok else '❌'} {html.escape(msg)}")
                if ok:
                    t["fail"].pop(coin, None)
                else:
                    _failed(t, coin, now, msg)
            except Exception as ex_:
                say(f"❌ <b>خطای سفارش</b> {html.escape(coin)}: {html.escape(repr(ex_)[:200])}")
                _failed(t, coin, now, repr(ex_))


def tick(st, now):
    """هر اسکن: تطبیق دوره‌ای، حذف سهم تریدرهای حذف‌شده، هشدار پوزیشن یتیم، کلید قطع زیان روزانه"""
    with LOCK:
        t = ts(st)
        if not (t["on"] or t["c"] or t["managed"] or is_live()) or now - t["last"] < RECON_S:
            return
        known = set((st.get("traders") or {}).keys())
        stale = [k for k in t["c"] if k.split(":", 1)[0] not in known]
        for k in stale:                                      # تریدر با /ban یا بازسازی کاملاً از فهرست رفته؛ رویدادی نمی‌آید
            del t["c"][k]
        if stale:
            say(f"ℹ️ {len(stale)} سهم از تریدرهای حذف‌شده از فهرست پاک شد؛ پوزیشن‌های مربوطه بسته می‌شود.", silent=True)
        eq = equity(st)
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if eq is not None and (t["on"] or t["c"] or t["managed"]):
            if t["day"] != day or not t["eq0"]:
                t["day"], t["eq0"] = day, eq
            elif DAILY_LOSS > 0 and eq < t["eq0"] * (1 - DAILY_LOSS):
                say(f"🛑 <b>کلید قطع زیان روزانه</b>: سرمایه از {t['eq0']:,.0f}$ به {eq:,.0f}$ رسید (حد {DAILY_LOSS * 100:.0f}٪). "
                    "ورود جدید متوقف و فقط پوزیشن‌های ربات بسته می‌شود؛ پوزیشن‌های دستی دست‌نخورده می‌مانند.")
                say(halt(st, now, f"زیان روزانه {DAILY_LOSS * 100:.0f}٪"))
                return
        if is_live():                                        # پوزیشنی که ربات نمی‌شناسد (مثلاً بعد از ری‌استارت بدون state)
            act = actual(st)
            if act:
                des = desired_net(t)
                for coin in act:
                    if coin not in des and coin not in t["managed"] and t["orph"].get(coin) != day:
                        t["orph"][coin] = day
                        say(f"⚠️ پوزیشن <b>{html.escape(coin)}</b> در حساب هست ولی ربات آن را نمی‌شناسد (دستی یا state پاک‌شده؟). "
                            f"ربات به آن دست نمی‌زند. بستن همه: /panic", silent=True)
        reconcile(st, now)


def halt(st, now, reason):
    """v79.3: کلید قطع زیان؛ مستقل از /panic. ورود جدید خاموش، فقط سهم/پوزیشن‌های ربات بسته می‌شود (دستی هرگز).
    وضعیت در state پایدار می‌ماند و فقط با /trade on صریح برداشته می‌شود."""
    with LOCK:
        t = ts(st)
        des = desired_net(t)
        t["on"] = False
        t["halt"] = {"ts": now, "reason": reason}
        t["c"] = {}
        act = actual(st)
        if act is None:
            return "❌ پوزیشن‌ها خوانده نشد؛ معامله متوقف شد ولی بستن انجام نشد. بعد از چند ثانیه خودکار دوباره تلاش می‌شود (reconcile)."
        res, bad = [], 0
        m = mids()
        for coin, bot_sz in des.items():
            a = act.get(coin, 0.0)
            if not a:
                continue
            full = abs(a) <= abs(bot_sz) * 1.05 + 1e-12
            try:
                if not is_live():
                    t["sim"][coin] = 0.0 if full else round(a - bot_sz, 8)
                    if full:
                        t["sim"].pop(coin, None)
                    res.append(f"🧪 {html.escape(coin)} {'بسته' if full else 'کاهش'} (DRY)")
                elif full:
                    ok, msg = _fmt_res(ex().market_close(coin, None, None, ORDER_SLIP))
                    bad += 0 if ok else 1
                    res.append(f"{'✅' if ok else '❌'} {html.escape(coin)} — {html.escape(msg)}")
                else:                                        # بخشی از پوزیشن دستی است؛ فقط سهم ربات کم می‌شود
                    dec = ex().info.asset_to_sz_decimals[ex().info.name_to_asset(coin)]
                    ok, msg = _fmt_res(ex().market_open(coin, bot_sz < 0, round(abs(bot_sz), dec), None, ORDER_SLIP))
                    bad += 0 if ok else 1
                    res.append(f"{'✅' if ok else '❌'} {html.escape(coin)} (فقط سهم ربات) — {html.escape(msg)}")
            except Exception as e_:
                bad += 1
                res.append(f"❌ {html.escape(coin)} — {html.escape(repr(e_)[:150])}")
        return "🛑 <b>توقف زیان روزانه</b> — ورود جدید خاموش؛ برای ادامه /trade on بزن.\n" + ("\n".join(res) or "پوزیشن بازی از ربات نبود.") + ("\n⚠️ برخی بسته نشد؛ دستی بررسی کن." if bad else "")


def panic(st, now=None):
    """بستن همه‌ی پوزیشن‌های حساب (حتی دستی) + خاموش کردن معامله + پاک‌کردن سهم‌ها"""
    with LOCK:
        t = ts(st)
        t["on"] = False
        t["c"] = {}
        t["bo"] = {}
        act = actual(st)
        if act is None:
            return "❌ پوزیشن‌های حساب خوانده نشد؛ معامله خاموش شد ولی بستن انجام نشد. دوباره /panic بزن یا از خود Hyperliquid ببند."
        if not act:
            t["managed"] = []
            return "🛑 معامله خاموش شد؛ پوزیشن بازی وجود نداشت."
        res, bad = [], 0
        for coin in list(act):
            try:
                if not is_live():
                    t["sim"].pop(coin, None)
                    res.append(f"🧪 {html.escape(coin)} بسته شد (DRY)")
                else:
                    ok, msg = _fmt_res(ex().market_close(coin, None, None, ORDER_SLIP))
                    bad += 0 if ok else 1
                    res.append(f"{'✅' if ok else '❌'} {html.escape(coin)} — {html.escape(msg)}")
            except Exception as e_:
                bad += 1
                res.append(f"❌ {html.escape(coin)} — {html.escape(repr(e_)[:150])}")
        if not bad:
            t["managed"] = []
        return "🛑 <b>PANIC</b> — معامله خاموش شد.\n" + "\n".join(res) + ("\n⚠️ برخی بسته نشد؛ دوباره /panic بزن یا دستی ببند." if bad else "")


def status(st):
    t = ts(st)
    eq = equity(st)
    des = desired_net(t)
    m = mids()
    v = M.verified_now() if hasattr(M, "verified_now") else None
    lines = [f"💱 <b>معامله‌ی خودکار</b>: {'🟢 روشن' if t['on'] else '🔴 خاموش (خروج و کاهش همچنان دنبال می‌شود)'}"
             + (f" · ⛔ توقف: {html.escape(str(t['halt'].get('reason')))}" if t.get("halt") else ""),
             f"مجوز معامله (تأییدشده‌ی تاریخچه): {'ناخوانا (Fail-closed)' if v is None else str(len(v)) + ' حساب'}",
             f"حالت: {mode_txt()}",
             f"سرمایه: {eq:,.0f}$" if eq is not None else "سرمایه: خوانده نشد",
             f"تنظیمات: تریدر ۱..{TOP} · ضریب {SCALE:g} · سقف اهرم {MAX_LEV:g} · سقف هر پوزیشن {MAX_POS_PCT * 100:.0f}٪ · سقف کل {MAX_EXPO_PCT * 100:.0f}٪ · حد زیان روزانه {DAILY_LOSS * 100:.0f}٪",
             f"فیلتر ورود: عمر رویداد ≤ {MAX_AGE_S:g}s · نگهداری میانه ≥ {MIN_HOLD_MIN:g}دقیقه · تأخیر ورود ≤ {MAX_DELAY_BPS:g}bps · لغزش ≤ {MAX_SLIP * 100:.2f}٪",
             f"سهم‌های کپی‌شده: {len(t['c'])}"]
    for coin, d in des.items():
        lines.append(f"  {'🟢 لانگ' if d > 0 else '🔴 شورت'} {html.escape(coin)} · هدف ≈{abs(d) * px(coin, m):,.0f}$")
    paused = [c for c, u in t["bo"].items() if u > time.time()]
    if paused:
        lines.append("⛔ متوقف‌شده بعد از خطا: " + ", ".join(html.escape(c) for c in paused))
    lines.append("/trade on · /trade off · /panic")
    return "\n".join(lines)


def command(text, st):
    parts = text.split()
    cmd = parts[0].split("@")[0].lower()
    t = ts(st)
    if cmd == "/panic":
        a1 = parts[1].lower() if len(parts) > 1 else ""
        if a1 != "confirm":                                  # v79.3: بستن همه‌ی پوزیشن‌ها (حتی دستی) فقط با تأیید صریح
            t["preq"] = time.time()
            return "⚠️ /panic <b>همه‌ی پوزیشن‌های حساب (حتی دستی)</b> را می‌بندد و معامله را خاموش می‌کند.\nبرای اجرا تا ۲ دقیقه بعد بنویس: <code>/panic confirm</code>"
        if time.time() - t.get("preq", 0) > 120:
            return "⏱️ درخواست /panic وجود ندارد یا منقضی شد. اول /panic را بزن، بعد تا ۲ دقیقه /panic confirm."
        t["preq"] = 0.0
        return panic(st, time.time())
    arg = parts[1].lower() if len(parts) > 1 else ""
    if arg == "on":
        t["halt"] = None                                     # فقط فرمان صریح توقف زیان روزانه را برمی‌دارد
        t["on"] = True
        t["day"], t["eq0"] = "", 0.0
        return "🟢 معامله روشن شد.\n" + mode_txt() + "\nفقط رویدادهای جدید کپی می‌شوند، نه پوزیشن‌هایی که از قبل باز بودند."
    if arg == "off":
        t["on"] = False
        return "🔴 معامله خاموش شد: ورود و افزایش جدید متوقف؛ بستن و کاهش تریدرها همچنان دنبال می‌شود. برای بستن فوری همه‌چیز: /panic"
    return status(st)
