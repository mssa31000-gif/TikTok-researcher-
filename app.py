#!/usr/bin/env python3
"""موقع بسيط لعرض معلومات حسابات تيك توك العامة."""
import json
import re
import time
from datetime import datetime, timezone

import requests
from flask import Flask, jsonify, request, Response

app = Flask(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept-Language": "ar,en;q=0.8",
}
PERM = {0: "للجميع 🌍", 1: "الأصدقاء 👥", 2: "لا أحد 🚫", 3: "لا أحد 🚫"}
USERNAME_RE = re.compile(r"^[A-Za-z0-9._]{1,40}$")


def YN(v):
    return "نعم ✅" if v else "لا ❌"


def ts(t):
    if not t:
        return "غير معروف"
    return datetime.fromtimestamp(int(t), tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


class LookupError_(Exception):
    pass


def fetch(username, retries=2):
    url = f"https://www.tiktok.com/@{username}"
    last = None
    for _ in range(retries + 1):
        try:
            r = requests.get(url, headers=HEADERS, timeout=20)
            if r.status_code == 404:
                raise LookupError_("الحساب غير موجود.")
            r.raise_for_status()
            m = re.search(
                r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>',
                r.text, re.S,
            )
            if not m:
                raise LookupError_("ما قدرت ألقى بيانات الصفحة (قد يكون تيك توك حظر الطلب مؤقتًا).")
            data = json.loads(m.group(1))
            detail = data.get("__DEFAULT_SCOPE__", {}).get("webapp.user-detail", {})
            if "userInfo" not in detail:
                raise LookupError_("الحساب غير موجود أو غير متاح.")
            return detail["userInfo"]
        except LookupError_ as e:
            last = e
            if "غير موجود" in str(e):
                break
            time.sleep(1.5)
        except requests.RequestException as e:
            last = LookupError_(f"مشكلة اتصال: {e}")
            time.sleep(1.5)
    raise last


def build_result(info):
    u, s = info["user"], info.get("stats", {})
    uid = u.get("id", "")
    tab = u.get("profileTab") or {}
    created = ts(int(uid) >> 32) if uid.isdigit() else ts(u.get("createTime"))
    comm = (u.get("commerceUserInfo") or {}).get("commerceUser")

    rows = [
        ["اسم المستخدم", u.get("uniqueId")],
        ["المعرف", uid],
        ["الاسم", u.get("nickname")],
        ["تاريخ الإنشاء", created],
        ["تعديل اليوزر", ts(u.get("uniqueIdModifyTime"))],
        ["تعديل الاسم", ts(u.get("nickNameModifyTime"))],
        ["الدولة", u.get("region")],
        ["اللغة", u.get("language")],
        ["حساب موثق", YN(u.get("verified"))],
        ["حساب خاص", YN(u.get("privateAccount"))],
        ["حساب سري", YN(u.get("secret"))],
        ["يمتلك متجر", YN(comm)],
        ["يبيع على تيك توك", YN(u.get("ttSeller"))],
        ["حساب منظمة", YN(u.get("isOrganization"))],
        ["المفضلة مفتوحة", YN(u.get("openFavorite"))],
        ["إعدادات التحميل", PERM.get(u.get("downloadSetting"), u.get("downloadSetting"))],
        ["إعدادات الدويتو", PERM.get(u.get("duetSetting"), u.get("duetSetting"))],
        ["إعدادات الستيتش", PERM.get(u.get("stitchSetting"), u.get("stitchSetting"))],
        ["إعدادات التعليقات", PERM.get(u.get("commentSetting"), u.get("commentSetting"))],
        ["عرض الموسيقى", YN(tab.get("showMusicTab"))],
        ["عرض الأسئلة", YN(tab.get("showQuestionTab"))],
        ["عرض القوائم", YN(tab.get("showPlayListTab"))],
        ["الرابط في البايو", (u.get("bioLink") or {}).get("link") or "—"],
    ]
    return {
        "username": u.get("uniqueId"),
        "nickname": u.get("nickname"),
        "avatar": u.get("avatarLarger") or u.get("avatarMedium"),
        "bio": u.get("signature") or "",
        "verified": bool(u.get("verified")),
        "stats": [
            ["المتابعين", s.get("followerCount")],
            ["يتابع", s.get("followingCount")],
            ["الأصدقاء", s.get("friendCount")],
            ["الإعجابات", s.get("heartCount")],
            ["الفيديوهات", s.get("videoCount")],
        ],
        "rows": rows,
        "raw": info,
    }


@app.get("/api/lookup")
def api_lookup():
    name = (request.args.get("u") or "").strip().lstrip("@")
    if not USERNAME_RE.match(name):
        return jsonify(error="اسم مستخدم غير صالح (حروف إنجليزية وأرقام ونقطة وشرطة سفلية فقط)."), 400
    try:
        return jsonify(build_result(fetch(name)))
    except LookupError_ as e:
        return jsonify(error=str(e)), 404
    except Exception as e:
        return jsonify(error=f"خطأ غير متوقع: {e}"), 500


PAGE = r"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>معلومات حساب تيك توك</title>
<style>
  :root{--bg:#0f1115;--card:#181b22;--line:#262a34;--text:#eef0f4;--mute:#9aa1b0;--accent:#25f4ee;--accent2:#fe2c55}
  @media (prefers-color-scheme: light){:root{--bg:#f5f6f8;--card:#fff;--line:#e3e6ec;--text:#14161b;--mute:#667085;--accent:#0a8f8a;--accent2:#e11d48}}
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--text);font-family:system-ui,"Segoe UI",Tahoma,sans-serif;line-height:1.6}
  main{max-width:760px;margin:0 auto;padding:32px 16px 64px}
  h1{font-size:1.6rem;margin:0 0 4px}
  .sub{color:var(--mute);margin:0 0 24px}
  form{display:flex;gap:8px}
  input{flex:1;padding:14px 16px;border-radius:12px;border:1px solid var(--line);background:var(--card);color:var(--text);font-size:1rem;direction:ltr;text-align:left}
  input:focus{outline:2px solid var(--accent);border-color:transparent}
  button{padding:0 22px;border:0;border-radius:12px;background:var(--accent2);color:#fff;font-size:1rem;font-weight:600;cursor:pointer}
  button:disabled{opacity:.6;cursor:wait}
  .msg{margin-top:20px;padding:14px 16px;border-radius:12px;background:var(--card);border:1px solid var(--line)}
  .err{border-color:var(--accent2);color:var(--accent2)}
  .profile{display:flex;gap:16px;align-items:center;margin:28px 0 16px}
  .profile img{width:88px;height:88px;border-radius:50%;object-fit:cover;background:var(--line)}
  .profile h2{margin:0;font-size:1.3rem}
  .profile .un{color:var(--mute);direction:ltr;text-align:right}
  .bio{white-space:pre-wrap;margin:0 0 16px;color:var(--mute)}
  .stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:10px;margin-bottom:16px}
  .stat{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px;text-align:center}
  .stat b{display:block;font-size:1.25rem}
  .stat span{color:var(--mute);font-size:.85rem}
  table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}
  td{padding:10px 14px;border-bottom:1px solid var(--line);vertical-align:top}
  tr:last-child td{border-bottom:0}
  td:first-child{color:var(--mute);width:42%}
  td:last-child{word-break:break-all}
  .actions{display:flex;gap:8px;margin-top:16px;flex-wrap:wrap}
  .actions button{padding:10px 16px;background:var(--card);color:var(--text);border:1px solid var(--line);font-weight:500}
  footer{margin-top:32px;color:var(--mute);font-size:.8rem}
</style>
</head>
<body>
<main>
  <h1>معلومات حساب تيك توك</h1>
  <p class="sub">اكتب اسم المستخدم لعرض البيانات العامة المتاحة للحساب.</p>
  <form id="f">
    <input id="u" placeholder="username" autocomplete="off" autocapitalize="off" spellcheck="false" required>
    <button id="b">بحث</button>
  </form>
  <div id="out"></div>
  <footer>البيانات العامة فقط، من صفحة الحساب في تيك توك.</footer>
</main>
<script>
const $ = id => document.getElementById(id);

function el(tag, cls, text){
  const e = document.createElement(tag);
  if(cls) e.className = cls;
  if(text !== undefined && text !== null) e.textContent = text;
  return e;
}
function fmt(n){ return typeof n === 'number' ? n.toLocaleString('en-US') : (n ?? '—'); }

function download(name, text, type){
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], {type}));
  a.download = name; a.click();
  URL.revokeObjectURL(a.href);
}

function render(d){
  const out = $('out'); out.replaceChildren();
  const p = el('div','profile');
  const img = document.createElement('img');
  img.referrerPolicy = 'no-referrer'; img.alt = '';
  if(d.avatar) img.src = d.avatar;
  const info = el('div');
  info.append(el('h2', null, d.nickname + (d.verified ? ' ✔️' : '')), el('div','un','@'+d.username));
  p.append(img, info); out.append(p);
  if(d.bio) out.append(el('p','bio',d.bio));

  const st = el('div','stats');
  d.stats.forEach(([k,v]) => { const s = el('div','stat'); s.append(el('b',null,fmt(v)), el('span',null,k)); st.append(s); });
  out.append(st);

  const t = document.createElement('table');
  d.rows.forEach(([k,v]) => { const tr = document.createElement('tr'); tr.append(el('td',null,k), el('td',null,v ?? '—')); t.append(tr); });
  out.append(t);

  const a = el('div','actions');
  const b1 = el('button',null,'تحميل التقرير (txt)');
  b1.onclick = () => download(`tiktok-${d.username}.txt`, d.rows.map(r=>r.join(': ')).join('\n'), 'text/plain');
  const b2 = el('button',null,'تحميل البيانات الخام (JSON)');
  b2.onclick = () => download(`tiktok-${d.username}.json`, JSON.stringify(d.raw,null,2), 'application/json');
  a.append(b1,b2); out.append(a);
}

$('f').addEventListener('submit', async e => {
  e.preventDefault();
  const name = $('u').value.trim().replace(/^@/,'');
  const out = $('out'), btn = $('b');
  btn.disabled = true; out.replaceChildren(el('div','msg','جارٍ البحث…'));
  try{
    const r = await fetch('/api/lookup?u=' + encodeURIComponent(name));
    const d = await r.json();
    if(!r.ok) throw new Error(d.error || 'حدث خطأ');
    render(d);
  }catch(err){
    out.replaceChildren(el('div','msg err', err.message));
  }finally{ btn.disabled = false; }
});
</script>
</body>
</html>
"""


@app.get("/")
def index():
    return Response(PAGE, mimetype="text/html")


if __name__ == "__main__":
    import os
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 5000)), debug=False)
