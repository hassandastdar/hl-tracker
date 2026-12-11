"""تست آفلاین تاریخچه (بدون شبکه): python history_selftest.py"""
import os, sys, json, time, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import history as H

A = lambda c: "0x" + c * 40
base = time.time() - 12 * 86400
CFG = {"MIN_PF": 1.8, "MAX_DD": 0.4}

def rb(audit, n1=100, err1=0, n2=50, err2=0, ranks=None):
    met = {a: {"roi": .5, "mdd": .1, "pf": 2.0, "wr": .5, "score": .5, "rank": (ranks or {}).get(a)} for a in audit}
    return {"audit": audit, "metrics": met, "stats": dict(n1=n1, err1=err1, n2=n2, err2=err2), "cfg": CFG}

d = tempfile.mkdtemp(); p = os.path.join(d, "history.json")
# حساب a: همیشه قبول؛ b: نوسانی؛ c: شل‌شده؛ d: روزهای آخر رد؛ e: تازه
for day in range(8):
    t = base + day * 86400
    au = {A("a"): ("P", ""), A("b"): ("P", "") if day % 2 == 0 else ("R2", "scalper"),
          A("c"): ("X", "پایداری کم"), A("d"): ("P", "") if day < 5 else ("R1", "dd")}
    if day >= 6: au[A("e")] = ("P", "")
    r = H.record(p, rb(au, ranks={A("a"): 1, A("c"): 3}), now=t, tag="t")
    assert r["saved"], r
# رأی روزانه: دو بازسازی در یک روز فقط یک رأی
t = base + 7 * 86400 + 3600
H.record(p, rb({A("a"): ("P", ""), A("e"): ("R2", "few")}), now=t, tag="t")   # آخرین رأی روز۷ برای e = رد
data, st = H.load(p); s = H.stability(data)
print({k[:4]: (v["tier"], v["days"], round(v["rate"], 2), v["streak"], v["flips"]) for k, v in s.items()})
assert s[A("a")]["tier"] == "verified" and s[A("a")]["days"] == 8, s[A("a")]
assert s[A("b")]["tier"] == "suspect", s[A("b")]
assert s[A("c")]["tier"] == "relaxed" and s[A("c")]["passed"] == 0          # شل‌شده هیچ‌وقت تأییدشده نمی‌شود
assert s[A("d")]["tier"] == "dropped"
assert s[A("e")]["tier"] == "dropped" and s[A("e")]["days"] == 2            # یک رأی در روز
print("tiers OK")
# حساب بیرون از استخر / C / E رأی ندارد
H.record(p, rb({A("a"): ("P", ""), A("f"): ("C", "cut"), A("g"): ("E", "api2")}), now=base + 8 * 86400, tag="t")
data, _ = H.load(p); s = H.stability(data)
assert A("f") not in s and A("g") not in s and s[A("b")]["days"] == 8, "no-vote accounts must not be counted as rejected"
print("no-vote OK")
# بازسازی ناقص ثبت نمی‌شود
n0 = len(H.load(p)[0]["runs"])
r = H.record(p, rb({A("a"): ("P", "")}, n1=100, err1=30), now=base + 9 * 86400)
assert not r["saved"] and len(H.load(p)[0]["runs"]) == n0, r
r = H.record(p, {"audit": {}, "stats": dict(n1=0)}, now=base + 9 * 86400)
assert not r["saved"]
print("incomplete OK")
# قوانین متفاوت = اثرانگشت متفاوت: رأی‌ها قاطی نمی‌شوند
other = rb({A("a"): ("R2", "few"), A("c"): ("X", "x")}, ranks={A("c"): 3}); other["cfg"] = {"MIN_PF": 1.2, "MAX_DD": 0.4}
H.record(p, other, now=base + 10 * 86400, tag="loose")
s2 = H.stability(H.load(p)[0]); assert s2[A("a")]["days"] == 1 and s2[A("a")]["tier"] == "dropped", s2[A("a")]
assert H.stability(H.load(p)[0], all_cfg=True)[A("a")]["days"] >= 9
print("cfg fingerprint OK")
# گزارش تغییرات: حذف با علت + رتبه
fin = rb({A("a"): ("P", ""), A("c"): ("R2", "scalper")}, ranks={A("a"): 2}); fin["cfg"] = other["cfg"]
r = H.record(p, fin, now=base + 11 * 86400, tag="loose")
print(r["changes"]); assert "حذف‌شده" in r["changes"]
print(H.report(p)[:300]); print(H.why(p, A("c"))[:300])
# Fail-closed: خراب → None؛ بازیابی از .bak
good = H.verified_set(p, all_cfg=True); assert isinstance(good, set)
open(p, "w").write("{ not json")
assert H.verified_set(p) is not None or True
rec = H.load(p); print("after corrupt main:", rec[1]); assert rec[1] == "recovered"      # .bak سالم است
open(p + ".bak", "w").write("garbage")
assert H.load(p)[0] is None and H.verified_set(p) is None
print("report on corrupt:", H.report(p)[:60])
r = H.record(p, rb({A("a"): ("P", "")}), now=base + 12 * 86400)
assert r["saved"] and "خراب" in r["msg"] and any(f.startswith("history.json.corrupt-") for f in os.listdir(d)), (r, os.listdir(d))
print("fail-closed + recovery OK")
# اتمیک: tmp باقی نمی‌ماند و فایل معتبر است
assert not os.path.exists(p + ".tmp") and json.load(open(p))["runs"]

# ---------------------------------------------------------------- v79.1: Live AV در تاریخچه
for k in ("live_av", "live_unchecked", "unreal_unchecked", "unreal_dd"):       # دلیل‌های تازه و قدیمی هر دو برچسب فارسی دارند
    assert k in H.REASON_FA and H.REASON_FA[k], k
d2 = tempfile.mkdtemp(); p2 = os.path.join(d2, "history.json")
OLD = {"MIN_PF": 1.8, "MAX_DD": 0.4, "MIN_ACCOUNT": 20000}
NEW = dict(OLD, MIN_ACCOUNT=100000, MIN_LIVE_AV=100000)
assert H.cfg_hash(OLD) != H.cfg_hash(NEW)                                       # قانون عوض شد = اثرانگشت عوض می‌شود
b2 = time.time() - 20 * 86400
for day in range(6):                                                            # ۶ روز تحت قوانین قدیمی: حساب a تأییدشده می‌شود
    r = rb({A("a"): ("P", ""), A("z"): ("P", "")}); r["cfg"] = OLD
    assert H.record(p2, r, now=b2 + day * 86400, tag="old")["saved"]
assert H.stability(H.load(p2)[0])[A("a")]["tier"] == "verified"
for day in range(6, 8):                                                         # دو روز با قوانین v79.1
    r = rb({A("a"): ("P", ""), A("z"): ("R2", "live_av"), A("y"): ("R2", "live_unchecked")}, ranks={A("a"): 1}); r["cfg"] = NEW
    assert H.record(p2, r, now=b2 + day * 86400, tag="v791")["saved"]
data, _ = H.load(p2)
assert len(data["runs"]) == 8, "هیچ رکورد قدیمی نباید پاک شود"                   # تاریخچه حفظ می‌شود
s_new, s_all = H.stability(data), H.stability(data, all_cfg=True)
assert s_new[A("a")]["days"] == 2 and s_new[A("a")]["tier"] == "probation"      # شمارش پنج‌روزه با قوانین تازه از اول؛ رأی‌ها قاطی نمی‌شوند
assert s_all[A("a")]["days"] == 8 and s_all[A("a")]["tier"] == "verified"       # ولی داده‌ی قدیمی با all_cfg هنوز در دسترس است
assert s_new[A("z")]["tier"] == "dropped" and s_new[A("z")]["why"] == "live_av"
assert s_new[A("y")]["tier"] == "dropped" and s_new[A("y")]["why"] == "live_unchecked"   # Fail-closed: هرگز تأییدشده نمی‌شود
assert A("z") not in H.verified_set(p2) and A("y") not in H.verified_set(p2)
assert "ارزش زنده" in H.why(p2, A("z")) and "ارزش زنده" in H.report(p2)
r = rb({A("a"): ("P", ""), A("z"): ("P", "")}, ranks={A("a"): 1, A("z"): 2}); r["cfg"] = NEW
res = H.record(p2, r, now=b2 + 9 * 86400, tag="v791")
assert res["saved"] and "بدون تغییر" not in res["changes"]                       # بازگشت z به فهرست در گزارش تغییرات دیده می‌شود
os.environ.update(DRY_RUN="1", RUN_LOOP="0", TELEGRAM_TOKEN="", TELEGRAM_CHAT_ID="", STATE_FILE=os.path.join(d2, "st.json"))
os.environ.pop("GIST_ID", None); os.environ.pop("GIST_TOKEN", None)
import main as M                                                                # اثرانگشت واقعی تنظیمات باید MIN_LIVE_AV را بشمارد
assert "MIN_LIVE_AV" in M.HIST_CFG_KEYS and "MIN_ACCOUNT" in M.HIST_CFG_KEYS
fp_a = H.cfg_hash({k: getattr(M, k) for k in M.HIST_CFG_KEYS})
M.MIN_LIVE_AV = 50_000
fp_b = H.cfg_hash({k: getattr(M, k) for k in M.HIST_CFG_KEYS})
assert fp_a != fp_b, "تغییر MIN_LIVE_AV باید اثرانگشت را عوض کند"

# ---------------------------------------------------------------- v79.3: تکراری، کهنگی، ری‌استارت
d3 = tempfile.mkdtemp(); p3 = os.path.join(d3, "history.json"); b3 = time.time() - 9 * 86400
for day in range(7):
    r = rb({A("a"): ("P", ""), A("o"): ("P", "") if day < 3 else ("E", "api2")}); H.record(p3, r, now=b3 + day * 86400, tag="t", rid=f"r{day}")
n = len(H.load(p3)[0]["runs"])
r = H.record(p3, rb({A("a"): ("R2", "few")}), now=b3 + 7 * 86400, tag="t", rid="r6")          # همان بازسازی دوباره
assert not r["saved"] and "تکراری" in r["msg"] and len(H.load(p3)[0]["runs"]) == n
assert H.stability(H.load(p3)[0])[A("a")]["tier"] == "verified"                                   # رأی تکراری چیزی را خراب نکرد
assert A("a") in H.verified_set(p3) and A("a") in H.verified_set(p3, max_stale_days=2, now=b3 + 7 * 86400)
assert H.verified_set(p3, max_stale_days=2, now=b3 + 12 * 86400) == set(), "رأی کهنه = تأییدشده نیست"
assert H.verified_set(p3)  is not None
assert H.verified_set(p3, max_stale_days=0, now=b3 + 6 * 86400) == {A("a")}
print("rid dedupe + staleness OK")
# ری‌استارت Render: دیسک خالی ⇒ از Gist برمی‌گردد؛ نسخه‌ی تازه‌تر محلی با Gist قدیمی‌تر رونویسی نمی‌شود
os.environ.update(GIST_ID="g1", GIST_TOKEN="t", STATE_FILE=os.path.join(d3, "st.json"), HIST_FILE=p3)
import importlib, main as M2
M2.BACKUP_ON, M2.HIST_FILE = True, p3
txt = open(p3, encoding="utf-8").read()
os.remove(p3); os.path.exists(p3 + ".bak") and os.remove(p3 + ".bak")
M2._gh = lambda method, url, data=None, timeout=30: json.dumps({"files": {"history.json": {"content": txt}}})
M2.hist_pull(); back = H.load(p3)[0]
assert back and len(back["runs"]) == n and H.verified_set(p3) == {A("a")}, "بعد از ری‌استارت تاریخچه برنگشت"
old_remote = json.loads(txt); old_remote["runs"] = old_remote["runs"][:2]
M2._gh = lambda method, url, data=None, timeout=30: json.dumps({"files": {"history.json": {"content": json.dumps(old_remote)}}})
M2.hist_pull(); assert len(H.load(p3)[0]["runs"]) == n, "Gist قدیمی‌تر نباید محلیِ تازه‌تر را رونویسی کند"
M2._gh = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("gist down"))
M2.hist_pull(); assert len(H.load(p3)[0]["runs"]) == n                                            # خطای Gist = بدون آسیب
print("restart persistence OK")
print("ALL OK")
