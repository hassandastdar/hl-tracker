"""تاریخچه‌ی دائمی بازسازی‌ها و امتیاز پایداری حساب‌ها — v77 (فقط کتابخانه‌ی استاندارد).

ایده: به‌جای «امروز چه کسی قبول شد؟» بپرسیم «چه کسی در طول زمان قابل‌اعتماد مانده؟».

• هر بازسازیِ *کامل* یک رکورد می‌شود: برای هر حسابِ استخر یک کد:
    P=قبول واقعی · X=شل‌شده · R1/R2=ردشده (مرحله‌ی ۱/۲) · C=تا مرحله‌ی ۲ نرسید (رأی ندارد) · E=خطای API (رأی ندارد)
• هر حساب در هر روز (UTC) فقط یک رأی دارد: آخرین رکورد کاملِ آن روز که برایش رأی دارد.
  حسابی که آن روز در استخر نبود (یا C/E بود) ردشده شمرده نمی‌شود.
• رده‌ها (فقط روی بازسازی‌هایی با «اثرانگشتِ تنظیمات» یکسان با آخرین اجرا، مگر all_cfg=True):
    verified  تأییدشده : ≥ HIST_MIN_DAYS روز رأی، نرخ قبولی ≥ HIST_MIN_RATE، آخرین رأی P، بدون نوسان زیاد
    suspect   مشکوک    : نوسان وضعیت زیاد (≥ ۳ تغییر و ≥ ۴۰٪ روزها)
    relaxed   شل‌شده   : آخرین رأی X (هیچ‌وقت تأییدشده نمی‌شود)
    probation آزمایشی  : بقیه‌ی حساب‌های درحال‌قبول (سابقه‌ی ناکافی)
    dropped   ردشده    : آخرین رأی R (دلیل نمایش داده می‌شود)
• Fail-closed: فایل خراب/ناخوانا ⇒ verified_set() مقدار None می‌دهد؛ مصرف‌کننده نباید هیچ‌کس را مجاز بداند.
• ذخیره‌ی اتمیک (tmp + fsync + replace) با یک نسخه‌ی .bak؛ اجرای ناقص هرگز تاریخچه را خراب نمی‌کند.
"""
import hashlib, json, os, time
from datetime import datetime, timezone

HIST_MIN_DAYS = int(os.getenv("HIST_MIN_DAYS", "5"))
HIST_MIN_RATE = float(os.getenv("HIST_MIN_RATE", "0.70"))
HIST_KEEP_DAYS = int(os.getenv("HIST_KEEP_DAYS", "60"))
HIST_RUNS_PER_DAY = int(os.getenv("HIST_RUNS_PER_DAY", "3"))
HIST_MIN_PASSED = int(os.getenv("HIST_MIN_PASSED", "4"))         # v79.3: حداقل روزِ «قبول واقعی (P)» برای مجوز معامله، جدا از نرخ
MAX_ERR_FRAC = float(os.getenv("HIST_MAX_ERR_FRAC", "0.05"))     # بیش از این سهم خطای API = بازسازی ناقص
VOTE = {"P": "P", "X": "X", "R1": "R", "R2": "R"}                 # کدهای دارای رأی
TIER_FA = {"verified": "✅ تأییدشده", "probation": "🟡 آزمایشی", "relaxed": "🟠 شل‌شده", "suspect": "⚠️ مشکوک", "dropped": "⛔ ردشده"}
REASON_FA = {"weak": "ضعیف/منفی/ROI کم", "smallav": "حساب کوچک", "young": "سابقه‌ی کم", "dd": "افت زیاد", "curdd": "افت فعلی",
             "incons": "ناپایدار ۳۰ روزه", "wkneg": "هفته‌ی منفی", "roihi": "ROI مشکوک", "choppy": "منحنی نامنظم", "lowsh": "Sharpe کم",
             "lowcons": "پایداری کم", "unrealistic": "WR/PF غیرواقعی", "few": "کم‌سفارش", "scalper": "اسکالپر", "lowpv": "سود/حجم کم",
             "thin": "نمونه‌ی کم", "payoff": "نسبت سود به ضرر کم", "quality": "کیفیت معاملات", "dd_realized": "افت واقعی زیاد", "invalid_dd": "افت نامعتبر (INVALID_DD)", "unreal_dd": "زیان باز زیاد", "unreal_unchecked": "زیان باز بررسی نشد", "live_av": "ارزش زنده‌ی حساب کم", "live_unchecked": "ارزش زنده/زیان باز بررسی نشد", "holdloss": "ضرر بزرگ/نگهداری ضررده", "holdloss_partial": "داده‌ی fills ناقص (ضرر پوزیشن قطعی نیست)", "corr": "همبستگی"}


def _day(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")


def cfg_hash(cfg):
    """اثرانگشت قوانین فیلتر (نه اندازه‌ی استخر/وزن‌ها)؛ بازسازی‌هایی با قوانین متفاوت با هم مقایسه نمی‌شوند"""
    blob = json.dumps({k: cfg[k] for k in sorted(cfg)}, sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()[:10]


# ------------------------------------------------------------------ ذخیره / بازیابی
def _read(path):
    with open(path, "r", encoding="utf-8") as f:
        d = json.load(f)
    if not isinstance(d, dict) or not isinstance(d.get("runs"), list):
        raise ValueError("bad history shape")
    return d


def load(path):
    """(data, status) — status: new | ok | recovered (از .bak) | corrupt (data=None؛ فایل کنار گذاشته شد)"""
    if not os.path.exists(path) and not os.path.exists(path + ".bak"):
        return {"v": 1, "runs": []}, "new"
    try:
        return _read(path), "ok"
    except Exception:
        pass
    try:
        d = _read(path + ".bak")
        return d, "recovered"
    except Exception:
        return None, "corrupt"


def _save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.flush()
        os.fsync(f.fileno())
    if os.path.exists(path):
        try:
            _read(path)                                   # فقط نسخه‌ی سالم را به .bak تبدیل کن
            os.replace(path, path + ".bak")
        except Exception:
            pass
    os.replace(tmp, path)


def _prune(data, now):
    cut = _day(now - HIST_KEEP_DAYS * 86400)
    runs = [r for r in data["runs"] if r.get("day", "") >= cut]
    per = {}
    keep = []
    for r in sorted(runs, key=lambda x: x["ts"], reverse=True):      # از هر روز فقط آخرین چند رکورد
        per[r["day"]] = per.get(r["day"], 0) + 1
        if per[r["day"]] <= HIST_RUNS_PER_DAY:
            keep.append(r)
    data["runs"] = sorted(keep, key=lambda x: x["ts"])


def is_complete(rebuild):
    st = rebuild.get("stats") or {}
    n1, n2 = st.get("n1", 0), st.get("n2", 0)
    if not rebuild.get("audit") or n1 <= 0:
        return False, "استخر خالی یا audit ندارد"
    if st.get("err1", 0) > MAX_ERR_FRAC * n1:
        return False, f"خطای API مرحله‌ی ۱ زیاد ({st.get('err1')}/{n1})"
    if n2 and st.get("err2", 0) > MAX_ERR_FRAC * n2:
        return False, f"خطای API مرحله‌ی ۲ زیاد ({st.get('err2')}/{n2})"
    return True, ""


def record(path, rebuild, now=None, tag="", cfg=None, rid=None):
    """نتیجه‌ی select_traders (M.REBUILD) را ثبت می‌کند. هرگز استثنا نمی‌اندازد.
    برمی‌گرداند dict(status, saved, complete, msg, changes(متن گزارش تغییرات یا ''))"""
    now = now or time.time()
    try:
        data, st = load(path)
        if data is None:                                   # خراب: کنار بگذار تا دیده شود، تاریخچه‌ی تازه شروع کن
            os.replace(path, f"{path}.corrupt-{int(now)}") if os.path.exists(path) else None
            data, st = {"v": 1, "runs": []}, "corrupt"
        ok, why = is_complete(rebuild)
        h = cfg_hash(cfg or rebuild.get("cfg") or {})
        if not ok:
            return dict(status=st, saved=False, complete=False, msg=f"بازسازی ناقص؛ رأی ثبت نشد ({why})", changes="")
        audit, met = rebuild["audit"], rebuild.get("metrics", {})
        acc = {}
        for a, (code, why_) in audit.items():
            m = met.get(a) or {}
            rnd = lambda v, n=3: None if v is None else round(float(v), n)
            acc[a] = [code, why_, m.get("rank"), rnd(m.get("score")), rnd(m.get("roi")), rnd(m.get("pf"), 2), rnd(m.get("wr")), rnd(m.get("mdd"))]
        if rid and any(r.get("rid") == rid for r in data["runs"]):          # v79.3: یک بازسازی دوبار ثبت نمی‌شود
            return dict(status=st, saved=False, complete=True, msg="این بازسازی قبلاً ثبت شده بود؛ تکراری ثبت نشد", changes="")
        prev_before = _latest(data, h)
        stt = rebuild.get("stats") or {}
        run = dict(id=f"{int(now)}", rid=rid, ts=now, day=_day(now), cfg=h, tag=tag, n=len(acc), n1=stt.get("n1"), n2=stt.get("n2"), acc=acc)
        data["runs"].append(run)
        _prune(data, now)
        _save(path, data)
        ch = changes_text(data, run, prev_before)
        msg = "ثبت شد" + (" (تاریخچه‌ی قبلی خراب بود؛ فایل کنار گذاشته و تاریخچه‌ی تازه شروع شد)" if st == "corrupt"
                          else " (از نسخه‌ی .bak بازیابی شد)" if st == "recovered" else "")
        return dict(status=st, saved=True, complete=True, msg=msg, changes=ch)
    except Exception as e:                                 # تاریخچه نباید اجرای اصلی را بشکند
        return dict(status="error", saved=False, complete=False, msg=f"خطا در ثبت تاریخچه: {e!r}", changes="")


def _latest(data, h):
    rs = [r for r in data["runs"] if r.get("cfg") == h]
    return rs[-1] if rs else None


# ------------------------------------------------------------------ امتیاز پایداری
def votes(data, h=None):
    """{addr: [(day, 'P'|'X'|'R', reason)]} — یک رأی در روز: آخرین رکوردِ آن روز که برای حساب رأی دارد"""
    per = {}
    for r in sorted(data["runs"], key=lambda x: x["ts"]):
        if h and r.get("cfg") != h:
            continue
        for a, v in r["acc"].items():
            vc = VOTE.get(v[0])
            if vc:
                per.setdefault(a, {})[r["day"]] = (vc, v[1])
    return {a: [(d, x[0], x[1]) for d, x in sorted(dv.items())] for a, dv in per.items()}


def stability(data, all_cfg=False):
    if not data["runs"]:
        return {}
    h = None if all_cfg else data["runs"][-1].get("cfg")
    out = {}
    for a, seq in votes(data, h).items():
        d = len(seq)
        p = sum(1 for _, c, _ in seq if c == "P")
        x = sum(1 for _, c, _ in seq if c == "X")
        good = [c in ("P", "X") for _, c, _ in seq]            # برای نوسان: «قبول (P/X)» در برابر «رد»
        flips = sum(1 for i in range(1, d) if good[i] != good[i - 1])
        streak = 0
        for _, c, _ in reversed(seq):
            if c == "P":
                streak += 1
            else:
                break
        last, last_why = seq[-1][1], seq[-1][2]
        rate = p / d if d else 0.0
        if d >= 4 and flips >= 3 and flips / d >= 0.4:
            tier = "suspect"                                  # نوسان زیاد از «ردشده/شل‌شده» جلوتر است تا دیده شود
        elif last == "R":
            tier = "dropped"
        elif last == "X":
            tier = "relaxed"
        elif d >= HIST_MIN_DAYS and rate >= HIST_MIN_RATE:
            tier = "verified"
        else:
            tier = "probation"
        out[a] = dict(days=d, passed=p, relaxed=x, rate=rate, streak=streak, flips=flips, last=last, why=last_why, tier=tier,
                      first_day=seq[0][0], last_day=seq[-1][0])
    return out


def verified_set(path, all_cfg=False, max_stale_days=None, now=None):
    """مجموعه‌ی آدرس‌های «تأییدشده»؛ None = تاریخچه ناخوانا/خراب ⇒ Fail-closed (هیچ‌کس مجاز نیست).
    v79.3: با max_stale_days، حسابی که آخرین رأی‌اش قدیمی‌تر از این تعداد روز است (مثلاً چند بازسازی پیاپی بی‌رأی/ناقص) تأییدشده نیست؛
    و حداقل HIST_MIN_PASSED روز «قبول واقعی» لازم است."""
    data, st = load(path)
    if data is None:
        return None
    cut = _day((now or time.time()) - max_stale_days * 86400) if max_stale_days is not None else None
    return {a for a, s in stability(data, all_cfg).items()
            if s["tier"] == "verified" and s["passed"] >= HIST_MIN_PASSED and (cut is None or s["last_day"] >= cut)}


# ------------------------------------------------------------------ گزارش‌ها
def _short(a):
    return f"{a[:8]}…{a[-4:]}"


def _rank_map(run):
    return {a: v[2] for a, v in run["acc"].items() if v[2] is not None}


def _tier_at(data, run, all_cfg=False):
    sub = {"runs": [r for r in data["runs"] if r["ts"] <= run["ts"]]}
    return {a: s["tier"] for a, s in stability(sub, all_cfg).items()}


def changes_text(data, run, prev):
    """تغییرات آخرین رکورد نسبت به رکورد قبلی با همان قوانین (prev ممکن است None باشد)"""
    if prev is None:
        return "ℹ️ این اولین رکورد با این تنظیمات است؛ مقایسه‌ای وجود ندارد."
    rk_new, rk_old = _rank_map(run), _rank_map(prev)
    lines = []
    new = [a for a in rk_new if a not in rk_old]
    gone = [a for a in rk_old if a not in rk_new]
    if new:
        lines.append("🆕 واردشده‌ها: " + " · ".join(f"{_short(a)} (#{rk_new[a]}، {run['acc'][a][0]})" for a in new))
    for a in gone:
        c, why = run["acc"].get(a, ["—", "خارج از استخر"])[:2]
        if c == "—":
            lines.append(f"➖ حذف‌شده: {_short(a)} — در استخر این بار نبود")
        elif VOTE.get(c):
            lines.append(f"➖ حذف‌شده: {_short(a)} — {REASON_FA.get(why, why or c)}")
        else:
            lines.append(f"➖ حذف‌شده: {_short(a)} — بررسی نشد ({'خطای API' if c == 'E' else 'بیرون از برش مرحله‌ی ۲'})")
    moved = [(a, rk_old[a], rk_new[a]) for a in rk_new if a in rk_old and rk_new[a] != rk_old[a]]
    if moved:
        lines.append("↕️ تغییر رتبه: " + " · ".join(f"{_short(a)} #{o}→#{n}" for a, o, n in moved))
    t_new, t_old = _tier_at(data, run), _tier_at(data, prev)
    chg = [(a, t_old[a], t_new[a]) for a in t_new if a in t_old and t_old[a] != t_new[a]]
    if chg:
        lines.append("🏷 تغییر رده: " + " · ".join(f"{_short(a)} {TIER_FA[o]}→{TIER_FA[n]}" for a, o, n in chg))
    falls = [a for a, o, n in chg if o == "verified" and n in ("suspect", "dropped", "relaxed")]
    if falls:
        lines.append("🚨 سقوط از «تأییدشده»: " + " · ".join(_short(a) for a in falls))
    return "\n".join(lines) if lines else "بدون تغییر نسبت به رکورد قبلی."


def report(path, all_cfg=False, limit=30):
    data, st = load(path)
    if data is None:
        return "❌ تاریخچه خراب یا ناخوانا است (Fail-closed: هیچ حسابی تأییدشده حساب نمی‌شود). فایل .corrupt-* را بررسی کن."
    if not data["runs"]:
        return "تاریخچه خالی است؛ اول termux_test را اجرا کن."
    s = stability(data, all_cfg)
    last = data["runs"][-1]
    days = sorted({r["day"] for r in data["runs"] if all_cfg or r["cfg"] == last["cfg"]})
    rows = sorted(s.items(), key=lambda kv: (["verified", "probation", "relaxed", "suspect", "dropped"].index(kv[1]["tier"]), -kv[1]["rate"], -kv[1]["days"]))
    out = [f"📚 تاریخچه: {len(data['runs'])} رکورد · {len(days)} روز با این تنظیمات (اثرانگشت {last['cfg']}) · وضعیت فایل: {st}",
           f"قانون تأیید: ≥{HIST_MIN_DAYS} روز و نرخ قبولی ≥{HIST_MIN_RATE:.0%}"
           + ("" if len(days) >= HIST_MIN_DAYS else f"  ⏳ هنوز فقط {len(days)} روز داریم؛ تا {HIST_MIN_DAYS} روز کسی «تأییدشده» نمی‌شود."), ""]
    if last.get("n2") is not None:
        out.append(f"آخرین اجرا [{last.get('tag') or '-'}]: {last.get('n1')} حساب در مرحله‌ی ۱ · فقط {last.get('n2')} حساب در مرحله‌ی ۲ بررسی شد (بقیه = بدون رأی)")
    cnt = {}
    for _, v in rows:
        cnt[v["tier"]] = cnt.get(v["tier"], 0) + 1
    out.append(" · ".join(f"{TIER_FA[t]} {cnt[t]}" for t in TIER_FA if t in cnt))
    out.append("")
    for a, v in rows[:limit]:
        if v["tier"] == "dropped" and v["days"] < 2:
            continue
        tail = f" — {REASON_FA.get(v['why'], v['why'])}" if v["tier"] in ("dropped", "relaxed") and v["why"] else ""
        out.append(f"{TIER_FA[v['tier']]} {a}  روز={v['days']} قبول={v['passed']} نرخ={v['rate']:.0%} رشته={v['streak']} نوسان={v['flips']}{tail}")
    return "\n".join(out)


def why(path, addr, all_cfg=False):
    addr = addr.lower()
    data, st = load(path)
    if data is None:
        return "❌ تاریخچه خراب/ناخوانا است."
    hist = [(r["day"], r["id"], r["tag"], r["acc"][addr]) for r in data["runs"] if addr in r["acc"]]
    if not hist:
        return f"{addr}\nدر هیچ رکوردی در استخر نبوده."
    s = stability(data, all_cfg).get(addr)
    out = [addr]
    if s:
        out.append(f"رده: {TIER_FA[s['tier']]} · روز رأی={s['days']} · قبول={s['passed']} · شل‌شده={s['relaxed']} · نرخ={s['rate']:.0%} · رشته={s['streak']} · نوسان={s['flips']}")
    names = {"P": "قبول", "X": "شل‌شده", "R1": "رد(۱)", "R2": "رد(۲)", "C": "بریده‌شده", "E": "خطای API"}
    for day, rid, tag, v in hist[-15:]:
        extra = f" · رتبه {v[2]}" if v[2] else ""
        met = " ".join(f"{k}={x}" for k, x in zip(("score", "roi", "pf", "wr", "mdd"), v[3:]) if x is not None)
        out.append(f"{day} [{tag or '-'}] {names.get(v[0], v[0])}{(' — ' + REASON_FA.get(v[1], v[1])) if v[1] else ''}{extra}  {met}")
    return "\n".join(out)
